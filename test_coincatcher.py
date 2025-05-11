"""
Test Coin Catcher Channel Bot Access

This script tests the bot's ability to send messages to the Coin Catcher channel.
"""

import logging
import sys
from simplified_telegram_bot import send_message, send_buy_signal

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("channel_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("channel_test")

def test_channel_access():
    """Test sending messages to the Coin Catcher channel"""
    # Coin Catcher channel
    channel_id = "@coincatcheraibot"
    
    logger.info(f"Testing message to channel: {channel_id}")
    
    # Simple text message first
    result = send_message(
        channel_id,
        "🔄 *Channel Connection Test*\n\nThis is a test message from your Solana memecoin signal bot. " +
        "If you can see this message, the bot is correctly configured to post in this channel."
    )
    
    if result:
        logger.info("✅ Channel test message successful!")
    else:
        logger.error("❌ Channel test message failed!")
        logger.error("Make sure the bot has been added to the channel as an administrator")
        return False
    
    # Test buy signal
    signal_result = send_buy_signal(
        channel_id,
        "TEST",
        "Test Token",
        "Soln3Ah3XVVdS5YKRmTJagw6G7FKzk5ZWj3CeLSKSKNS",
        85,  # confidence
        600000,  # market cap
        30000,  # volume_5min
        55000,  # liquidity
        5,  # created_hours_ago
        75,  # social_score
        1   # risk_level
    )
    
    if signal_result:
        logger.info("✅ Channel buy signal successful!")
    else:
        logger.error("❌ Channel buy signal failed!")
        return False
    
    logger.info("🎉 All channel tests passed! The bot is correctly connected to Coin Catcher.")
    return True

if __name__ == "__main__":
    success = test_channel_access()
    if success:
        print("\n✅ Channel access is working correctly!")
        print("Check the Coin Catcher channel for the test messages.")
    else:
        print("\n❌ Channel access test failed!")
        print("Make sure you've added the bot as an admin to the Coin Catcher channel!")
        print("Channel username should be: @coincatcheraibot")