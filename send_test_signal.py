#!/usr/bin/env python3
"""
Send Test Signal

This script sends a test signal to verify the Telegram system is working.
"""

import os
import sys
import logging
from enhanced_telegram_sender import EnhancedTelegramSender

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_signal")

def send_test_signal():
    """Send a test signal to verify Telegram is working"""
    logger.info("Sending test signal...")
    
    # Create test token data
    test_token_data = {
        "name": "Test Signal Token",
        "symbol": "TEST",
        "address": "TestTokenAddress123456789ABCDEF",
        "market_cap": 125000,
        "volume_5min": 2500,
        "liquidity": 35000,
        "age_hours": 6.5,
        "social_score": 70,
        "confidence_score": 75,
        "risk_level": 2,
        "signal_type": "BUY",
        "decision_score": 75.0
    }
    
    try:
        # Create sender and send signal
        sender = EnhancedTelegramSender()
        success = sender.send_signal(test_token_data)
        
        if success:
            logger.info("✅ Test signal sent successfully!")
            print("✅ Test signal sent successfully to your Telegram channel!")
            return True
        else:
            logger.error("❌ Test signal failed to send")
            print("❌ Test signal failed to send")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error sending test signal: {e}")
        print(f"❌ Error sending test signal: {e}")
        return False

if __name__ == "__main__":
    success = send_test_signal()
    sys.exit(0 if success else 1)