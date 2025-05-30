#!/usr/bin/env python3
"""
Test Telegram Fix

This script tests if the Telegram formatting error has been resolved
by simulating a buy signal with real token data structure.
"""

import sys
import logging
from reliable_telegram_sender import send_buy_signal

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_telegram")

def test_telegram_formatting():
    """Test the Telegram formatting with a realistic token structure"""
    logger.info("Testing Telegram formatting fix...")
    
    # Create test token data that matches the structure from the failed signals
    test_token_data = {
        "name": "Test Token",
        "symbol": "TEST",
        "address": "TEST123456789ABCDEF",
        "market_cap": 150000,
        "volume_5min": 3000,
        "liquidity": 45000,
        "age_hours": 8.5,
        "social_score": 65,
        "confidence_score": 68,
        "risk_level": 2,
        "signal_type": "BUY",
        "decision_score": 68.5
    }
    
    try:
        # Test the send_buy_signal function
        logger.info("Attempting to format buy signal...")
        success = send_buy_signal(test_token_data)
        
        if success:
            logger.info("✅ Telegram formatting test PASSED - signal sent successfully!")
            return True
        else:
            logger.error("❌ Telegram formatting test FAILED - signal not sent")
            return False
            
    except Exception as e:
        logger.error(f"❌ Telegram formatting test FAILED with error: {e}")
        return False

if __name__ == "__main__":
    success = test_telegram_formatting()
    if success:
        print("\n✅ The Telegram formatting error has been FIXED!")
        print("Future buy signals should now send successfully to the Coin Catcher channel.")
    else:
        print("\n❌ The Telegram formatting error is NOT FIXED yet.")
        print("Additional debugging may be needed.")
    
    sys.exit(0 if success else 1)