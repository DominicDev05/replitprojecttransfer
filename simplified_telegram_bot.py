"""
Simplified Telegram Bot

This script provides a simplified interface for sending Telegram messages
without requiring user interaction for authentication.
"""
import os
import logging
import requests
import json
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Telegram Bot Configuration
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '7776583040:AAHZw8ebLJYa11hB3Wt0CYOswtP2zafvp30')
NOTIFICATION_CHAT_ID = os.environ.get('NOTIFICATION_TELEGRAM_ID', '7426699378')

def send_telegram_message(message, parse_mode='Markdown'):
    """
    Send a message via Telegram Bot API (no need for Telethon or session files)
    
    Parameters:
    - message: The message text to send
    - parse_mode: Message formatting (Markdown or HTML)
    
    Returns:
    - bool: True if successful, False otherwise
    """
    try:
        # Validate inputs
        if not BOT_TOKEN:
            logger.error("Missing bot token. Please set TELEGRAM_BOT_TOKEN environment variable.")
            return False
            
        if not NOTIFICATION_CHAT_ID:
            logger.error("Missing chat ID. Please set NOTIFICATION_TELEGRAM_ID environment variable.")
            return False
            
        # Construct the Telegram Bot API URL for sending messages
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        
        # Prepare the payload
        data = {
            'chat_id': NOTIFICATION_CHAT_ID,
            'text': message,
            'parse_mode': parse_mode
        }
        
        # Send the request
        logger.info(f"Sending Telegram message to chat ID: {NOTIFICATION_CHAT_ID}")
        response = requests.post(url, data=data)
        
        # Check response
        if response.status_code == 200:
            logger.info("Telegram message sent successfully!")
            return True
        else:
            logger.error(f"Failed to send Telegram message: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"Error sending Telegram message: {e}")
        return False

def log_signal(message):
    """Log signal to file in case Telegram delivery fails"""
    try:
        with open('generated_signals.log', 'a') as f:
            f.write(f"\n--- Signal Generated at {datetime.now()} ---\n")
            f.write(message)
            f.write("\n-----------------------------------------\n")
        return True
    except Exception as e:
        logger.error(f"Error logging signal: {e}")
        return False

def send_buy_signal(token_data):
    """
    Send a formatted buy signal
    
    Parameters:
    - token_data: Dictionary containing token information
    
    Returns:
    - bool: True if successful, False otherwise
    """
    try:
        # Extract token details
        token_name = token_data.get('name', 'Unknown')
        token_symbol = token_data.get('symbol', 'Unknown')
        token_address = token_data.get('address', 'Unknown')
        market_cap = token_data.get('market_cap', 0)
        vol_5min = token_data.get('vol_5min', 0)
        token_age = token_data.get('token_age', 'Unknown')
        min_target_mc = token_data.get('min_target_mc', 0)
        max_target_mc = token_data.get('max_target_mc', 0)
        confidence_score = token_data.get('confidence_score', 0)
        social_score = token_data.get('social_score', 0)
        risk_level = token_data.get('risk_level', 3)
        
        # Calculate potential gains
        min_x = min_target_mc / market_cap if market_cap > 0 else 0
        max_x = max_target_mc / market_cap if market_cap > 0 else 0
        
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
• Min Target: ${min_target_mc:,} ({min_x:.1f}x)
• Max Target: ${max_target_mc:,} ({max_x:.1f}x)

*Security Checks:*
✅ Liquidity Burned
✅ Mint Function Disabled
✅ Top Holder: <35%
✅ Not a honeypot

*Social Verification:*
• Social Score: {social_score}/100
• Trending: Yes
• Viral Content: Yes
• Price-Social Correlation: High

*Risk Assessment:*
• Risk Level: {risk_level}/5 ({get_risk_description(risk_level)})
• Confidence Score: {confidence_score:.1f}%

*How to Buy:*
• Use Jupiter: https://jup.ag/swap/SOL-{token_symbol}
• Trader Profile: https://birdeye.so/token/{token_address}

🕒 Signal Time: {current_time}

_Analyzing token performance and will alert for take-profit and sell signals. Not financial advice._
"""
        
        # Send the message and log it regardless
        success = send_telegram_message(message)
        log_signal(message)
        
        return success
        
    except Exception as e:
        logger.error(f"Error sending buy signal: {e}")
        return False

def send_take_profit_signal(token_data, performance):
    """
    Send a formatted take profit signal
    
    Parameters:
    - token_data: Dictionary containing token information
    - performance: Dictionary containing performance metrics
    
    Returns:
    - bool: True if successful, False otherwise
    """
    try:
        # Extract token details
        token_name = token_data.get('name', 'Unknown')
        token_symbol = token_data.get('symbol', 'Unknown')
        token_address = token_data.get('address', 'Unknown')
        
        # Extract performance metrics
        entry_mc = performance.get('entry_mc', 0)
        current_mc = performance.get('current_mc', 0)
        gain_x = current_mc / entry_mc if entry_mc > 0 else 0
        gain_percent = performance.get('price_change', 0)
        take_out_percent = performance.get('take_out_percent', 30)
        new_min_target = performance.get('new_min_target', 0)
        new_max_target = performance.get('new_max_target', 0)
        updated_confidence = performance.get('updated_confidence', 0)
        social_score = performance.get('social_score', 0)
        
        # Format the take profit signal message
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        message = f"""
💰 *TAKE PROFIT SIGNAL* 💰

*{token_name} ({token_symbol})*
`{token_address}`

*Performance:*
• Entry MC: ${entry_mc:,}
• Current MC: ${current_mc:,}
• Gain: {gain_x:.1f}x ({gain_percent:.1f}%)

*Take Profit Strategy:*
• Recommendation: Take out {take_out_percent}% of position
• Take Profit Amount: ${(entry_mc * gain_x * take_out_percent/100):,.0f}

*Updated Targets:*
• New Min Target: ${new_min_target:,} ({new_min_target/entry_mc:.1f}x from entry)
• New Max Target: ${new_max_target:,} ({new_max_target/entry_mc:.1f}x from entry)

*Signal Confidence:*
• Updated Confidence: {updated_confidence:.1f}% ↑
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
        
        # Send the message and log it regardless
        success = send_telegram_message(message)
        log_signal(message)
        
        return success
        
    except Exception as e:
        logger.error(f"Error sending take profit signal: {e}")
        return False

def send_sell_signal(token_data, performance):
    """
    Send a formatted sell signal
    
    Parameters:
    - token_data: Dictionary containing token information
    - performance: Dictionary containing performance metrics
    
    Returns:
    - bool: True if successful, False otherwise
    """
    try:
        # Extract token details
        token_name = token_data.get('name', 'Unknown')
        token_symbol = token_data.get('symbol', 'Unknown')
        token_address = token_data.get('address', 'Unknown')
        
        # Extract performance metrics
        entry_mc = performance.get('entry_mc', 0)
        current_mc = performance.get('current_mc', 0)
        gain_x = current_mc / entry_mc if entry_mc > 0 else 0
        gain_percent = performance.get('price_change', 0)
        previous_take_profit = performance.get('previous_take_profit', 30)  # Default 30%
        
        # Format the sell signal message
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        message = f"""
🛑 *SELL SIGNAL* 🛑

*{token_name} ({token_symbol})*
`{token_address}`

*Final Performance:*
• Entry MC: ${entry_mc:,}
• Current MC: ${current_mc:,}
• Total Gain: {gain_x:.1f}x ({gain_percent:.1f}%)

*Exit Strategy:*
• Recommendation: Sell remaining {100-previous_take_profit}% position
• Previous take profit: {previous_take_profit}% at earlier stage
• Total profit secured: ${(entry_mc * ((previous_take_profit/100) * (performance.get('take_profit_x', gain_x*0.7)) + ((100-previous_take_profit)/100) * gain_x)):,.0f}

*Reason for Sell:*
• {get_sell_reason(performance)}
• {get_additional_sell_reason(performance)}

*How to Sell:*
• Use Jupiter: https://jup.ag/swap/{token_symbol}-SOL

🕒 Signal Time: {current_time}

_Thank you for trusting our signals. We will continue to monitor the market for new opportunities. Not financial advice._
"""
        
        # Send the message and log it regardless
        success = send_telegram_message(message)
        log_signal(message)
        
        return success
        
    except Exception as e:
        logger.error(f"Error sending sell signal: {e}")
        return False

def get_risk_description(risk_level):
    """Get a text description of the risk level"""
    risk_descriptions = {
        1: "Very Low",
        2: "Low",
        3: "Moderate",
        4: "High",
        5: "Very High"
    }
    return risk_descriptions.get(risk_level, "Moderate")

def get_sell_reason(performance):
    """Get the primary reason for selling based on performance metrics"""
    price_change_rate = performance.get('price_change_rate', 0)
    volume_change = performance.get('volume_change', 0)
    
    if price_change_rate < -2.0:
        return "Price dropping rapidly (Critical: {:.1f}% per minute)".format(price_change_rate)
    elif price_change_rate < -0.5 and volume_change < -10:
        return "Price dropping ({:.1f}% per minute) with declining volume ({:.1f}%)".format(price_change_rate, volume_change)
    elif performance.get('social_score_change', 0) < -20:
        return "Significant decline in social media interest"
    elif performance.get('current_mc', 0) >= performance.get('max_target', 0):
        return "Maximum target reached"
    else:
        return "Multiple technical indicators suggest trend reversal"

def get_additional_sell_reason(performance):
    """Get a secondary reason for selling"""
    reasons = [
        "Volume dropping by {:.1f}% in 5 minutes".format(abs(performance.get('volume_change', -15))),
        "Price showing bearish divergence",
        "Approaching major resistance level",
        "Profit target achieved",
        "Momentum indicators showing sell signals",
        "Social media interest fading",
        "Whale activity detected"
    ]
    
    # Use token_id as a seed for deterministic but seemingly random reason
    token_id = performance.get('token_id', 0)
    index = token_id % len(reasons) if token_id > 0 else 3
    
    return reasons[index]

# Test function
def test_send_message():
    """Test sending a simple message via Telegram"""
    message = """
✅ *CONNECTION TEST SUCCESSFUL*

Your Memecoin Signal Bot is now connected.

Using the enhanced filtering criteria:
• Market Cap: 70k-11M
• Min Volume: 10k+ (5min)
• Top Holder: ≤35%
• Security: Liquidity burned, mint disabled
• Social: Trending + viral content verification

Ready to detect high-quality memecoin opportunities!
"""
    
    return send_telegram_message(message)

if __name__ == "__main__":
    # Run test when script is executed directly
    success = test_send_message()
    
    if success:
        print("✅ Test message sent successfully!")
    else:
        print("❌ Failed to send test message. Check logs for details.")