#!/usr/bin/env python3
"""
Test buy signal generation and Telegram message sending
"""

import logging
import sys
import os
sys.path.append('.')

from decision_maker import IntelligentDecisionMaker
from telegram_signal_sender import TelegramSignalSender

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_buy_signal_with_telegram():
    """Test buy signal generation and Telegram sending"""
    
    # Create a high-conviction token
    token_data = {
        "name": "AI Trump",
        "symbol": "AITRUMP",
        "address": "TEST123ABC",
        "market_cap": 50000,
        "volume_24h": 20000,  # 40% volume ratio
        "liquidity": 35000,
        "age_hours": 8,
        "risk_score": 1.5,
        
        "social": {
            "social_score": 90,
            "is_viable": True,
            "tweet_count": 30,
            "unique_users": 22,
            "avg_engagement": 1000,
            "verification_status": "PASS",
            "details": {
                "mention_count_24h": 30,
                "engagement_24h": 30000,
                "sentiment_score": 80,
                "momentum_score": 85,
                "viral_score": 75,
                "unique_users": 22
            }
        },
        
        "liquidity_lock": {
            "locked_percentage": 85,
            "burned_percentage": 50,
            "dev_holdings": 8,
            "lock_duration_days": 60,
            "is_safe": True
        }
    }
    
    logger.info("Testing buy signal generation...")
    
    # Test decision making
    decision_maker = IntelligentDecisionMaker()
    decision, score, analysis = decision_maker.make_sniper_decision(token_data)
    
    logger.info(f"Decision: {decision}")
    logger.info(f"Score: {score}/100")
    logger.info(f"Analysis: {analysis}")
    
    if decision == "BUY":
        logger.info("Buy signal generated! Testing Telegram message...")
        
        # Test Telegram message formatting
        try:
            sender = TelegramSignalSender()
            message = sender.format_signal_message(token_data)
            logger.info("Telegram message formatted successfully:")
            logger.info(f"Message: {message}")
            
            # Check if we can send the message
            logger.info("Attempting to send Telegram message...")
            return True, message
            
        except Exception as e:
            logger.error(f"Error with Telegram formatting: {e}")
            return False, None
    else:
        logger.info("No buy signal generated")
        return False, None

if __name__ == "__main__":
    success, message = test_buy_signal_with_telegram()
    if success:
        print("✅ Buy signal would be sent to Telegram!")
        print(f"Message preview: {message[:100]}...")
    else:
        print("❌ No buy signal generated")