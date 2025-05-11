"""
Test Telegram Notification

This script tests the updated Telegram notification system to ensure it correctly
sends messages to your personal Telegram ID.
"""

import logging
import sys
from simplified_telegram_bot import send_message, send_buy_signal

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("notification_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("notification_test")

def test_notification():
    """Test sending a notification to your personal Telegram ID"""
    # Your personal Telegram ID from config.py
    personal_id = 7426699378
    
    logger.info(f"Testing notification to personal ID: {personal_id}")
    
    # Simple text message first
    result = send_message(
        personal_id,
        "🧪 *Test Notification*\n\nThis is a test of the fixed notification system that now sends to your personal Telegram ID."
    )
    
    if result:
        logger.info("✅ Simple notification successful!")
    else:
        logger.error("❌ Simple notification failed!")
        return False
    
    # Test buy signal
    signal_result = send_buy_signal(
        personal_id,
        "TEST",
        "Test Token",
        "Soln3Ah3XVVdS5YKRmTJagw6G7FKzk5ZWj3CeLSKSKNS",
        80,  # confidence
        500000,  # market cap
        25000,  # volume_5min
        50000,  # liquidity
        4,  # created_hours_ago
        70,  # social_score
        2   # risk_level
    )
    
    if signal_result:
        logger.info("✅ Buy signal notification successful!")
    else:
        logger.error("❌ Buy signal notification failed!")
        return False
    
    logger.info("🎉 All notification tests passed! The fix is working.")
    return True

if __name__ == "__main__":
    success = test_notification()
    if success:
        print("\n✅ Notification system is working correctly!")
        print("Check your Telegram account for the test messages.")
    else:
        print("\n❌ Notification test failed!")
        print("Check the logs for error details.")