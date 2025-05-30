#!/usr/bin/env python3
"""
Simple Pipeline Test

Tests the Telegram signal system with a realistic token data structure
that mimics what the actual pipeline would generate.
"""

import logging
from datetime import datetime
from telegram_signal_sender import send_telegram_message, TelegramSignalSender

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pipeline_test")

def create_realistic_token_data():
    """Create realistic token data that matches the pipeline structure"""
    return {
        "name": "Enhanced Confidence Test",
        "symbol": "ECT",
        "address": "ECT456def789GHI012jkl345MNO678pqr901STU234vwx567YZ890",
        "market_cap": 89000,
        "volume_5min": 75000,  # High volume for confidence boost
        "liquidity": 45000,
        "age_hours": 1.5,
        "signal_type": "BUY",
        "decision_score": 85.0,
        "social_score": 72,  # Above 60 threshold
        "security_score": 8.5,
        "dev_holdings_pct": 8.2,  # Low dev holdings
        "risk_level": 1.5,  # Very low risk
        "locked_percentage": 85.0,  # High liquidity lock
        "price_change_10m": 15.2,  # Recent price pump
        "price_change_15m": 25.8,  # Strong momentum
        "prediction": {
            "confidence_score": 85.0,
            "risk_level": 1.5,
            "target_multiplier": 6.2
        },
        "timestamp": datetime.now().timestamp()
    }

def test_telegram_formatting():
    """Test the Telegram message formatting and sending"""
    logger.info("Testing Telegram signal formatting and sending...")
    
    # Create test token data
    token_data = create_realistic_token_data()
    
    # Initialize sender
    sender = TelegramSignalSender()
    
    # Format message
    message = sender.format_signal_message(token_data)
    
    # Add test prefix
    test_message = f"🧪 <b>FORMATTING TEST</b> 🧪\n\n{message}\n\n<i>This tests the new clean formatting style.</i>"
    
    # Send message
    success = send_telegram_message(test_message)
    
    if success:
        logger.info("✅ Telegram formatting test completed successfully!")
        print("\n✅ Formatting test passed!")
        print("Check your Telegram channel to see the clean, professional formatting.")
        return True
    else:
        logger.error("❌ Telegram formatting test failed")
        print("\n❌ Formatting test failed!")
        return False

if __name__ == "__main__":
    success = test_telegram_formatting()
    exit(0 if success else 1)