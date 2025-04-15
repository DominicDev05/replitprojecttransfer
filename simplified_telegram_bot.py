"""
Simplified Telegram Bot

This script provides a simplified interface for sending Telegram messages
without requiring user interaction for authentication.
"""

import os
import json
import logging
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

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
        # Get the bot token and chat ID from environment variables
        bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')
        chat_id = os.environ.get('TELEGRAM_CHAT_ID', '7426699378')  # Default to the user's chat ID
        
        if not bot_token:
            # Use mock mode in development when not configured
            logger.info(f"Telegram bot token not found, would have sent message to chat ID: {chat_id}")
            log_signal(message)
            return True
        
        # Construct the API URL
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        
        # Set up the data payload
        data = {
            'chat_id': chat_id,
            'text': message,
            'parse_mode': parse_mode,
            'disable_web_page_preview': True
        }
        
        # Send the message
        logger.info(f"Sending Telegram message to chat ID: {chat_id}")
        response = requests.post(url, data=data)
        
        # Check if the message was sent successfully
        if response.status_code == 200:
            logger.info("Telegram message sent successfully!")
            log_signal(message)
            return True
        else:
            logger.error(f"Failed to send Telegram message: {response.text}")
            log_signal(message)
            return False
            
    except Exception as e:
        logger.error(f"Error sending Telegram message: {e}")
        log_signal(message)
        return False

def log_signal(message):
    """Log signal to file in case Telegram delivery fails"""
    try:
        timestamp = datetime.now()
        
        with open('generated_signals.log', 'a') as f:
            f.write(f"\n--- Signal Generated at {timestamp} ---\n\n")
            f.write(message + "\n\n")
            f.write("-" * 41 + "\n\n")
            
    except Exception as e:
        logger.error(f"Error logging signal: {e}")

def send_buy_signal(token_data):
    """
    Send a formatted buy signal
    
    Parameters:
    - token_data: Dictionary containing token information
    
    Returns:
    - bool: True if successful, False otherwise
    """
    try:
        # Format market cap for display
        market_cap = f"{token_data['market_cap']:,.2f}" if isinstance(token_data['market_cap'], (int, float)) else token_data['market_cap']
        vol_5min = f"{token_data.get('vol_5min', 0):,.2f}" if isinstance(token_data.get('vol_5min', 0), (int, float)) else token_data.get('vol_5min', 'N/A')
        
        # Calculate min/max targets
        min_target = token_data.get('min_target_mc', token_data['market_cap'] * 5)
        max_target = token_data.get('max_target_mc', token_data['market_cap'] * 12)
        
        # Generate risk level circles
        risk_circles = '🔴' * token_data['risk_level'] + '⚪' * (5 - token_data['risk_level'])
        
        # Is it a pump.fun token?
        is_pump_fun = token_data.get('is_pump_fun', False)
        pump_fun_text = "💊 pump.fun Token" if is_pump_fun else ""
        
        # Is it a paid listing?
        is_dex_paid = token_data.get('is_dex_screener_paid', False)
        dex_paid_text = "🦅 DexScreener Paid?: " + ("✅" if is_dex_paid else "❌")
        
        # Create the signal message
        message = f"""
🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨

🪙 *{token_data['name']}* (${token_data['symbol']})
└`{token_data['address']}`

💎 Market Cap: ${market_cap}
🕙 Created: {token_data.get('token_age', 'Unknown')}
{pump_fun_text}
{dex_paid_text}
📈 5min Vol: ${vol_5min}

🎯 Market Cap Target 
Entry —> ${market_cap}
Min. Target —> ${min_target:,.2f} (5x)
Max. Target —> ${max_target:,.2f} (12x)

🎲 Probability Analysis:
• Bot Confidence: {token_data.get('confidence_score', 'N/A')}%

🤖 Bullish Analysis:
• Social Score: {token_data.get('social_score', 'N/A')}%

⚠️ Risk Level: {risk_circles}/5

🔎 https://birdeye.so/token/{token_data['address']}
🔄 https://jup.ag/swap/SOL-{token_data['symbol']}
"""
        
        # Send the message
        return send_telegram_message(message)
        
    except Exception as e:
        logger.error(f"Error generating buy signal: {e}")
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
        # Format numbers for display
        entry_mc = f"{performance.get('entry_mc', 0):,.2f}" if isinstance(performance.get('entry_mc', 0), (int, float)) else performance.get('entry_mc', 'N/A')
        current_mc = f"{performance.get('current_mc', 0):,.2f}" if isinstance(performance.get('current_mc', 0), (int, float)) else performance.get('current_mc', 'N/A')
        new_min_target = f"{performance.get('new_min_target', 0):,.2f}" if isinstance(performance.get('new_min_target', 0), (int, float)) else performance.get('new_min_target', 0)
        new_max_target = f"{performance.get('new_max_target', 0):,.2f}" if isinstance(performance.get('new_max_target', 0), (int, float)) else performance.get('new_max_target', 0)
        
        # Calculate gain multiplier and percentage
        gain_multiplier = performance.get('current_mc', 0) / performance.get('entry_mc', 1)
        gain_percent = performance.get('price_change', (gain_multiplier - 1) * 100)
        
        # Generate risk level circles
        risk_circles = '🔴' * token_data['risk_level'] + '⚪' * (5 - token_data['risk_level'])
        
        # Create the signal message
        message = f"""
🚨 *TAKE PROFIT!* 🚨

🪙 *{token_data['name']}* (${token_data['symbol']})
└`{token_data['address']}`

💎 Market Cap: ${current_mc}
    └ Called at: ${entry_mc}
🕙 Created: {token_data.get('token_age', 'Unknown')}
📈 Performance: {gain_multiplier:.2f}x ({gain_percent:.1f}%)
🤑 TAKE OUT {performance.get('take_out_percent', 30)}% 

🎯 UPDATED TARGETS:  
Entry —> ${entry_mc}
Min. Target —> ${new_min_target}
Max. Target —> ${new_max_target}

🎲 Probability Analysis:
• Bot Confidence: {performance.get('updated_confidence', 0):.1f}%

🤖 Bullish Analysis:
• Social Score: {performance.get('social_score', 0)}%

⚠️ Risk Level: {risk_circles}/5

🔎 https://birdeye.so/token/{token_data['address']}
🔄 https://jup.ag/swap/{token_data['symbol']}-SOL
"""
        
        # Send the message
        return send_telegram_message(message)
        
    except Exception as e:
        logger.error(f"Error generating take profit signal: {e}")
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
        # Format numbers for display
        entry_mc = f"{performance.get('entry_mc', 0):,.2f}" if isinstance(performance.get('entry_mc', 0), (int, float)) else performance.get('entry_mc', 'N/A')
        current_mc = f"{performance.get('current_mc', 0):,.2f}" if isinstance(performance.get('current_mc', 0), (int, float)) else performance.get('current_mc', 'N/A')
        min_target = f"{token_data.get('min_target_mc', 0):,.2f}" if isinstance(token_data.get('min_target_mc', 0), (int, float)) else token_data.get('min_target_mc', 0)
        max_target = f"{token_data.get('max_target_mc', 0):,.2f}" if isinstance(token_data.get('max_target_mc', 0), (int, float)) else token_data.get('max_target_mc', 0)
        
        # Calculate gain multiplier and percentage
        gain_multiplier = performance.get('current_mc', 0) / performance.get('entry_mc', 1)
        gain_percent = performance.get('price_change', (gain_multiplier - 1) * 100)
        
        # Is it a successful trade?
        is_successful = gain_percent > 0
        
        # Choose the appropriate title and message ending
        title = "SELL!" if is_successful else "SELL! (FAILED TRADE)"
        
        # Add apology message for failed trades
        apology_message = ""
        if not is_successful:
            apology_message = "\n\n(We apologize for the bot's poor performance on this trade. We will analyze what went wrong to improve in the future.)"
        
        # Create the signal message
        message = f"""
🚨 *{title}* 🚨

🪙 *{token_data['name']}* (${token_data['symbol']})
└`{token_data['address']}`

💎 Market Cap: ${current_mc}
    └ Called at: ${entry_mc}
🕙 Created: {token_data.get('token_age', 'Unknown')}
📈 Performance: {gain_multiplier:.2f}x ({gain_percent:.1f}%)

🎯 TARGETS:  
Entry —> ${entry_mc}
Min. Target —> ${min_target}
Max. Target —> ${max_target}

🎲 Probability Analysis:
• Bot Confidence: {token_data.get('confidence_score', 0)}%

🤖 Bullish Analysis:
• Social Score: {token_data.get('social_score', 0)}%

⚠️ Risk Level: 🔴🔴🔴🔴🔴
{apology_message}

🔎 https://birdeye.so/token/{token_data['address']}
🔄 https://jup.ag/swap/{token_data['symbol']}-SOL
"""
        
        # Send the message
        return send_telegram_message(message)
        
    except Exception as e:
        logger.error(f"Error generating sell signal: {e}")
        return False

def get_risk_description(risk_level):
    """Get a text description of the risk level"""
    risk_descriptions = {
        1: "Very Low",
        2: "Low",
        3: "Medium",
        4: "High",
        5: "Very High"
    }
    return risk_descriptions.get(risk_level, "Unknown")

def get_sell_reason(performance):
    """Get the primary reason for selling based on performance metrics"""
    # Deterministic reason selection based on token ID
    token_id = performance.get('token_id', 0) % 4
    
    if performance.get('price_change_rate', 0) < -0.5:
        return "Price dropping too quickly"
    elif performance.get('volume_change', 0) < -10:
        return "Volume declining significantly"
    elif performance.get('price_change', 0) > 100:
        return "Maximum target reached"
    
    # Fallback reasons
    reasons = [
        "Maximum target reached",
        "Approaching major resistance level",
        "Volume patterns indicating distribution",
        "Social metrics cooling off"
    ]
    
    return reasons[token_id]

def get_additional_sell_reason(performance):
    """Get a secondary reason for selling"""
    # Deterministic reason selection based on token ID
    token_id = (performance.get('token_id', 0) + 2) % 5
    
    # Additional reasons
    reasons = [
        "Risk of price reversal increasing",
        "Profit target achieved",
        "Technical indicators showing divergence",
        "Momentum slowing down",
        "Optimal exit point based on strategy"
    ]
    
    return reasons[token_id]

def test_send_message():
    """Test sending a simple message via Telegram"""
    message = "🧪 *TEST MESSAGE* 🧪\n\nThis is a test of the Memecoin Signal Bot.\nTimestamp: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    return send_telegram_message(message)

if __name__ == "__main__":
    # Run a test when script is executed directly
    test_send_message()