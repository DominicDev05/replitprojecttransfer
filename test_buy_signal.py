"""
Test Buy Signal Message

This script tests sending a formatted buy signal via Telegram.
It simulates the process of detecting and notifying about a potential memecoin opportunity.
"""
import sys
import os
import logging
import asyncio
import random
from datetime import datetime
from telethon import TelegramClient
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, NOTIFICATION_TELEGRAM_ID

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def generate_test_buy_signal():
    """
    Generate a formatted test buy signal
    """
    # Sample token data
    token_name = "MoonLambo"
    token_symbol = "LAMBO"
    token_address = "LAMB0YSvDF71xCZf8oVx4rYWdKjN8JqmSixX7Hm2Taf"
    market_cap = 720000  # $720k
    token_age = "6 hours"
    vol_5min = 15000  # $15k
    min_target_mc = 2880000  # 4x
    max_target_mc = 7200000  # 10x
    confidence_score = 82.5
    social_score = 76
    risk_level = 2
    
    # Format the buy signal message
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    message = f"""
🚨 *BUY SIGNAL DETECTED* 🚨

*{token_name} ({token_symbol})*
`{token_address}`

*Price Analysis:*
• Market Cap: ${market_cap:,}
• 5min Volume: ${vol_5min:,}
• Token Age: {token_age}

*Target Projections:*
• Min Target: ${min_target_mc:,} (4.0x)
• Max Target: ${max_target_mc:,} (10.0x)

*Security Checks:*
✅ Liquidity Burned
✅ Mint Function Disabled
✅ Top Holder: 26.3%
✅ Not a honeypot

*Social Verification:*
• Social Score: {social_score}/100
• Trending: Yes
• Viral Content: Yes
• Price-Social Correlation: High

*Risk Assessment:*
• Risk Level: {risk_level}/5 (Low)
• Confidence Score: {confidence_score}%

*How to Buy:*
• Use Jupiter: https://jup.ag/swap/SOL-{token_symbol}
• Trader Profile: https://birdeye.so/token/{token_address}

🕒 Signal Time: {current_time}

_Analyzing token performance and will alert for take-profit and sell signals. Not financial advice._
"""
    return message

async def send_test_buy_signal():
    """
    Send a test buy signal via Telegram
    """
    # Check if we have the required credentials
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        logger.error("Missing Telegram API credentials. Please provide your API ID and Hash.")
        return False
    
    if not NOTIFICATION_TELEGRAM_ID:
        logger.error("Missing notification target. Please set NOTIFICATION_TELEGRAM_ID in config.py")
        return False
    
    # Use a persistent session
    session_name = 'memecoin_signal_bot'
    
    try:
        # Create client
        logger.info(f"Creating Telegram client with API ID: {TELEGRAM_API_ID}")
        client = TelegramClient(session_name, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram
        logger.info("Connecting to Telegram...")
        await client.connect()
        
        # Check if already authorized
        if not await client.is_user_authorized():
            logger.error("Not authenticated. Please run auth_telegram_once.py first.")
            await client.disconnect()
            return False
        
        # Generate and send buy signal
        buy_signal = generate_test_buy_signal()
        
        logger.info(f"Sending buy signal to {NOTIFICATION_TELEGRAM_ID}...")
        await client.send_message(NOTIFICATION_TELEGRAM_ID, buy_signal, parse_mode='markdown')
        logger.info("Buy signal sent successfully")
        
        # Disconnect when done
        await client.disconnect()
        return True
        
    except Exception as e:
        logger.error(f"Error sending buy signal: {e}", exc_info=True)
        return False

async def main():
    """Main function"""
    success = await send_test_buy_signal()
    if success:
        print("\n✅ Buy signal test SUCCESSFUL!")
        print(f"Check your Telegram account to confirm you received the buy signal")
    else:
        print("\n❌ Buy signal test FAILED!")
        print("See the log output above for details on what went wrong")

if __name__ == "__main__":
    # Run the test
    asyncio.run(main())