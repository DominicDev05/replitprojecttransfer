"""
Test Full Signal Cycle

This script tests the complete signal cycle (buy → take profit → sell)
by sending each signal with a short delay between them.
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

# Sample token data
token_name = "MoonLambo"
token_symbol = "LAMBO"
token_address = "LAMB0YSvDF71xCZf8oVx4rYWdKjN8JqmSixX7Hm2Taf"
initial_mc = 720000  # $720k
token_age = "6 hours"

def generate_buy_signal():
    """Generate a formatted buy signal"""
    vol_5min = 15000  # $15k
    min_target_mc = 2880000  # 4x
    max_target_mc = 7200000  # 10x
    confidence_score = 82.5
    social_score = 76
    risk_level = 2
    
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    message = f"""
🚨 *BUY SIGNAL DETECTED* 🚨

*{token_name} ({token_symbol})*
`{token_address}`

*Price Analysis:*
• Market Cap: ${initial_mc:,}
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

def generate_take_profit_signal():
    """Generate a formatted take profit signal"""
    current_mc = 1584000  # $1.58M (2.2x from initial)
    gain_x = 2.2
    gain_percent = 120
    take_out_percent = 30
    new_min_target = 3740000  # Higher min target
    new_max_target = 8640000  # Higher max target
    updated_confidence = 88.5
    social_score = 82
    
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    message = f"""
💰 *TAKE PROFIT SIGNAL* 💰

*{token_name} ({token_symbol})*
`{token_address}`

*Performance:*
• Entry MC: ${initial_mc:,}
• Current MC: ${current_mc:,}
• Gain: {gain_x}x ({gain_percent}%)

*Take Profit Strategy:*
• Recommendation: Take out {take_out_percent}% of position
• Take Profit Amount: ${(initial_mc * gain_x * take_out_percent/100):,.0f}

*Updated Targets:*
• New Min Target: ${new_min_target:,} (5.2x from entry)
• New Max Target: ${new_max_target:,} (12.0x from entry)

*Signal Confidence:*
• Updated Confidence: {updated_confidence}% ↑
• Social Score: {social_score}/100 ↑

*Market Conditions:*
• Volume Trend: Increasing
• Social Activity: Strong
• Price Action: Bullish consolidation

*How to Sell:*
• Use Jupiter: https://jup.ag/swap/{token_symbol}-SOL

🕒 Signal Time: {current_time}

_Continuing to monitor performance for final sell signal. Not financial advice._
"""
    return message

def generate_sell_signal():
    """Generate a formatted sell signal"""
    current_mc = 3816000  # $3.82M (5.3x from initial)
    gain_x = 5.3
    gain_percent = 430
    remaining_percentage = 70  # After taking 30% profit earlier
    
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    message = f"""
🛑 *SELL SIGNAL* 🛑

*{token_name} ({token_symbol})*
`{token_address}`

*Final Performance:*
• Entry MC: ${initial_mc:,}
• Current MC: ${current_mc:,}
• Total Gain: {gain_x}x ({gain_percent}%)

*Exit Strategy:*
• Recommendation: Sell remaining {remaining_percentage}% position
• Previous take profit: 30% at 2.2x
• Total profit secured: ${(initial_mc * (0.3 * 2.2 + 0.7 * 5.3)):,.0f}

*Reason for Sell:*
• Volume dropping by 25% in 5 minutes
• Price showing bearish divergence
• Approaching major resistance level
• Profit target achieved

*How to Sell:*
• Use Jupiter: https://jup.ag/swap/{token_symbol}-SOL

🕒 Signal Time: {current_time}

_Thank you for trusting our signals. We will continue to monitor the market for new opportunities. Not financial advice._
"""
    return message

async def send_signal_cycle():
    """
    Send a complete cycle of signals (buy → take profit → sell)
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
        
        # 1. Send Buy Signal
        buy_signal = generate_buy_signal()
        logger.info(f"Sending BUY signal to {NOTIFICATION_TELEGRAM_ID}...")
        await client.send_message(NOTIFICATION_TELEGRAM_ID, buy_signal, parse_mode='markdown')
        logger.info("Buy signal sent successfully")
        
        # Wait a few seconds before next signal
        logger.info("Waiting 10 seconds before sending take profit signal...")
        await asyncio.sleep(10)
        
        # 2. Send Take Profit Signal
        take_profit_signal = generate_take_profit_signal()
        logger.info(f"Sending TAKE PROFIT signal to {NOTIFICATION_TELEGRAM_ID}...")
        await client.send_message(NOTIFICATION_TELEGRAM_ID, take_profit_signal, parse_mode='markdown')
        logger.info("Take profit signal sent successfully")
        
        # Wait a few seconds before next signal
        logger.info("Waiting 10 seconds before sending sell signal...")
        await asyncio.sleep(10)
        
        # 3. Send Sell Signal
        sell_signal = generate_sell_signal()
        logger.info(f"Sending SELL signal to {NOTIFICATION_TELEGRAM_ID}...")
        await client.send_message(NOTIFICATION_TELEGRAM_ID, sell_signal, parse_mode='markdown')
        logger.info("Sell signal sent successfully")
        
        # Disconnect when done
        await client.disconnect()
        return True
        
    except Exception as e:
        logger.error(f"Error sending signal cycle: {e}", exc_info=True)
        return False

async def main():
    """Main function"""
    success = await send_signal_cycle()
    if success:
        print("\n✅ Signal cycle test SUCCESSFUL!")
        print(f"Check your Telegram account to confirm you received all three signals")
    else:
        print("\n❌ Signal cycle test FAILED!")
        print("See the log output above for details on what went wrong")

if __name__ == "__main__":
    # Run the test
    asyncio.run(main())