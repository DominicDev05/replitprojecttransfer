#!/usr/bin/env python3
"""
Test Telegram Delivery

This script tests if the Telegram formatting error has been resolved
by sending a test signal with the current token format.
"""

import sys
import logging
from reliable_telegram_sender import send_buy_signal

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_telegram_delivery")

def create_test_token_data():
    """Create realistic test token data matching the current format"""
    return {
        "address": "EWJLM2qnwgiRaxNcyXW7Ux3ityeNbYbsfnJwiK8Qbonk",
        "name": "Test Token",
        "symbol": "TEST",
        "market_cap": 15000.0,
        "volume_5min": 2500.0,
        "volume_30min_avg": 1200.0,
        "age_hours": 8.5,
        "risk_level": 3.2,
        "liquidity": 25000.0,
        "created_at": "2024-06-03 20:30:00",
        "signal_type": "early_entry",
        "conviction_score": 6,
        "detailed_analysis": "🚨 NEW MEMECOIN OPPORTUNITY DETECTED 🚨\nConviction: 6/12 points\nPromising early indicators found",
        "social": {
            "tweet_count": 20,
            "unique_users": 17,
            "avg_engagement": 1.9,
            "social_score": 65
        }
    }

def test_telegram_delivery():
    """Test if Telegram signal delivery works without formatting errors"""
    logger.info("Testing Telegram signal delivery...")
    
    try:
        # Create test token data
        token_data = create_test_token_data()
        
        # Test the signal sending
        logger.info("Attempting to send test signal...")
        success = send_buy_signal(token_data)
        
        if success:
            logger.info("✅ TEST PASSED: Telegram signal sent successfully!")
            print("\n✅ SUCCESS! The Telegram formatting error has been FIXED!")
            print("The bot can now send buy signals to your channel.")
            return True
        else:
            logger.error("❌ TEST FAILED: Signal could not be sent")
            print("\n❌ FAILED: Signal could not be sent (check credentials or network)")
            return False
            
    except Exception as e:
        logger.error(f"❌ TEST ERROR: {e}")
        print(f"\n❌ ERROR: {e}")
        return False

if __name__ == "__main__":
    success = test_telegram_delivery()
    sys.exit(0 if success else 1)