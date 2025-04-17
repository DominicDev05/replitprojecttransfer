"""
Simplified Telegram Bot

This module provides a simplified interface for sending messages through Telegram.
It handles message formatting and delivery using the Telegram Bot API.
"""

import os
import requests
import logging
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

# Get API token from environment
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')

# Telegram API URL
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

# Message templates
BUY_SIGNAL_TEMPLATE = """
🚨 *BUY SIGNAL* 🚨

*{symbol}* - {name}

*Confidence Score:* {confidence}%
*Market Cap:* ${market_cap:,.0f}

*Contract:* `{address}`

💰 *Strategy:*
- Buy now
- Take profit at +100%
- Cut loss if price drops rapidly

⏰ Signal Time: {time}
"""

TAKE_PROFIT_TEMPLATE = """
💰 *TAKE PROFIT* 💰

*{symbol}* - {name}

*Gain:* +{gain:.1f}%
*Market Cap:* ${market_cap:,.0f}

*Contract:* `{address}`

💰 *Strategy:*
- Sell 50-75% of position
- Let the rest ride with stop loss

⏰ Signal Time: {time}
"""

SELL_SIGNAL_TEMPLATE = """
🔴 *SELL SIGNAL* 🔴

*{symbol}* - {name}

*Performance:* {performance:+.1f}%
*Market Cap:* ${market_cap:,.0f}

*Contract:* `{address}`

💰 *Reason:*
- Price dropping quickly
- Volume declining

⏰ Signal Time: {time}
"""

def send_message(chat_id, message, parse_mode="Markdown"):
    """
    Send a message to a Telegram chat
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - message: The message text to send
    - parse_mode: The parsing mode (Markdown or HTML)
    
    Returns:
    - dict: The Telegram API response
    """
    logger.info(f"Sending Telegram message to chat ID: {chat_id}")
    
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set")
        return None
    
    url = f"{TELEGRAM_API_URL}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": parse_mode
    }
    
    try:
        response = requests.post(url, data=data)
        response.raise_for_status()
        logger.info("Telegram message sent successfully!")
        return response.json()
    except Exception as e:
        logger.error(f"Failed to send Telegram message: {e}")
        return None

def send_buy_signal(chat_id, symbol, name, address, confidence_score, market_cap):
    """
    Send a buy signal message
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - symbol: The token symbol
    - name: The token name
    - address: The token contract address
    - confidence_score: The confidence score (0-100)
    - market_cap: The token's market cap
    
    Returns:
    - dict: The Telegram API response
    """
    message = BUY_SIGNAL_TEMPLATE.format(
        symbol=symbol,
        name=name,
        address=address,
        confidence=int(confidence_score),
        market_cap=market_cap,
        time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    
    return send_message(chat_id, message)

def send_take_profit_signal(chat_id, symbol, name, address, gain_percentage, market_cap):
    """
    Send a take profit signal message
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - symbol: The token symbol
    - name: The token name
    - address: The token contract address
    - gain_percentage: The percentage gain
    - market_cap: The token's market cap
    
    Returns:
    - dict: The Telegram API response
    """
    message = TAKE_PROFIT_TEMPLATE.format(
        symbol=symbol,
        name=name,
        address=address,
        gain=gain_percentage,
        market_cap=market_cap,
        time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    
    return send_message(chat_id, message)

def send_sell_signal(chat_id, symbol, name, address, performance, market_cap):
    """
    Send a sell signal message
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - symbol: The token symbol
    - name: The token name
    - address: The token contract address
    - performance: The overall performance percentage
    - market_cap: The token's market cap
    
    Returns:
    - dict: The Telegram API response
    """
    message = SELL_SIGNAL_TEMPLATE.format(
        symbol=symbol,
        name=name,
        address=address,
        performance=performance,
        market_cap=market_cap,
        time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    
    return send_message(chat_id, message)

# Test function
def test_messaging():
    """Test the messaging functionality"""
    test_chat_id = os.environ.get('TELEGRAM_CHAT_ID') or "7426699378"
    
    # Test basic message
    send_message(test_chat_id, "🤖 *Testing Telegram Bot*\n\nThis is a test message from the Memecoin Signal Bot.")
    
    # Test buy signal
    send_buy_signal(
        test_chat_id,
        "DOGE",
        "Dogecoin",
        "FAKE123456789",
        85,
        5000000
    )
    
    # Test take profit signal
    send_take_profit_signal(
        test_chat_id,
        "DOGE",
        "Dogecoin",
        "FAKE123456789",
        120.5,
        6100000
    )
    
    # Test sell signal
    send_sell_signal(
        test_chat_id,
        "DOGE",
        "Dogecoin",
        "FAKE123456789",
        85.3,
        4800000
    )

if __name__ == "__main__":
    test_messaging()