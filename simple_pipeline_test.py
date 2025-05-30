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
        "name": "Dynamic Target Test",
        "symbol": "DTT",
        "address": "DTT123def456GHI789jkl012MNO345pqr678STU901vwx234YZ567",
        "market_cap": 125000,
        "volume_5min": 8500,
        "liquidity": 45000,
        "age_hours": 2.8,
        "signal_type": "BUY",
        "decision_score": 78.2,
        "social_score": 85,
        "security_score": 7.2,
        "dev_holdings_pct": 12.3,
        "risk_level": 1.8,
        "prediction": {
            "confidence_score": 78.2,
            "risk_level": 1.8,
            "target_multiplier": 5.1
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