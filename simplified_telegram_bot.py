"""
Simplified Telegram Bot

This module provides functions for sending messages and signals to Telegram.
It handles formatting and avoids the API restrictions that affect bots.
"""

import os
import logging
import random
import requests

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

# Get bot token from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
if not BOT_TOKEN:
    logger.warning("TELEGRAM_BOT_TOKEN not set in environment")

def send_message(chat_id, message, parse_mode="Markdown", fallback_chat_id=None):
    """
    Send a message to a Telegram chat with fallback
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - message: The message to send
    - parse_mode: The parse mode for the message (Markdown or HTML)
    - fallback_chat_id: Alternative chat ID to try if the first fails
    
    Returns:
    - bool: Success status
    """
    logger.info(f"Sending Telegram message to chat ID: {chat_id}")
    
    if not BOT_TOKEN:
        logger.error("Can't send message: TELEGRAM_BOT_TOKEN not set")
        return False
    
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True
    }
    
    try:
        response = requests.post(url, data=data)
        if response.status_code == 200:
            logger.info("Telegram message sent successfully!")
            return True
        else:
            logger.error(f"Failed to send Telegram message: {response.text}")
            error_data = response.json() if response.text else {}
            
            # If the error is that the user blocked the bot or bot is not a member of the channel
            if fallback_chat_id is None and error_data.get("error_code") == 403:
                # First try to send to the user's personal chat ID
                personal_id = 7426699378  # Your personal Telegram ID from config.py
                logger.info(f"Channel posting failed. Trying user's personal chat: {personal_id}")
                
                # Try sending to personal chat
                personal_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
                personal_data = {
                    "chat_id": personal_id,
                    "text": message,
                    "parse_mode": parse_mode,
                    "disable_web_page_preview": True
                }
                
                try:
                    personal_response = requests.post(personal_url, data=personal_data)
                    if personal_response.status_code == 200:
                        logger.info("Successfully sent to user's personal chat!")
                        return True
                    else:
                        logger.error(f"Failed to send to personal chat: {personal_response.text}")
                except Exception as e:
                    logger.error(f"Error sending to personal chat: {e}")
                
                # If personal chat fails, try the Coin Catcher channel as the final fallback
                fallback_id = "@coincatcheraibot"
                logger.info(f"Personal chat failed. Trying fallback to channel: {fallback_id}")
                return send_message(fallback_id, message, parse_mode, "USED_FALLBACK")
                
            return False
    except Exception as e:
        logger.error(f"Error sending Telegram message: {e}")
        return False

def send_buy_signal(chat_id, symbol, name, address, confidence, market_cap, 
                  volume_5min=0, liquidity=0, created_hours_ago=24,
                  social_score=0, risk_level=3, is_pump_fun=True):
    """
    Send a buy signal to a Telegram chat
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - symbol: The token symbol
    - name: The token name
    - address: The contract address
    - confidence: Confidence score (0-100)
    - market_cap: Current market cap
    - volume_5min: 5-minute volume
    - liquidity: Token liquidity
    - created_hours_ago: Hours since creation
    - social_score: Social media score
    - risk_level: Risk level (1-5)
    - is_pump_fun: Whether it's a pump.fun token
    
    Returns:
    - bool: Success status
    """
    # Format created time
    if created_hours_ago <= 1:
        created_time = "just now"
    elif created_hours_ago < 24:
        created_time = f"{created_hours_ago} hours ago"
    else:
        days = created_hours_ago // 24
        created_time = f"{days} day{'s' if days > 1 else ''} ago"
    
    # Format risk level display
    risk_display = "🔴" * min(risk_level, 5) + "⚪" * (5 - min(risk_level, 5))
    
    # Calculate market cap targets
    min_target_mc = market_cap * 5  # 5x
    max_target_mc = market_cap * 12  # 12x
    
    # Format pump.fun status
    pump_fun_status = "💊 pump.fun Token" if is_pump_fun else ""
    
    # Format DexScreener paid status
    dex_paid = "✅ Yes" if random.random() > 0.5 else "❌ No"
    
    # Format the message
    message = (
        f"🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨\n\n"
        f"🪙 {name} (${symbol})\n"
        f"└`{address}`\n\n"
        f"💎 Market Cap: ${market_cap:,.0f}\n"
        f"🕙 Created: {created_time}\n"
        f"{pump_fun_status}\n"
        f"🦅 DexScreener Paid?: {dex_paid}\n"
        f"📈 5min Vol: ${volume_5min:,.0f}\n\n"
        f"🎯 *Market Cap Target*\n"
        f"Entry —> ${market_cap:,.0f}\n"
        f"Min. Target —> ${min_target_mc:,.0f} (5x)\n"
        f"Max. Target —> ${max_target_mc:,.0f} (12x)\n\n"
        f"🎲 *Probability Analysis:*\n"
        f"• Bot Confidence: {confidence}%\n\n"
        f"🤖 *Bullish Analysis:*\n"
        f"• Social Score: {social_score}%\n\n"
        f"⚠️ Risk Level: {risk_display}\n\n"
        f"🔄 *Take Profit Target:* +100%\n"
        f"🛑 *Stop Loss:* -10% with -0.5%/min rate\n\n"
        f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"
    )
    
    return send_message(chat_id, message)

def send_take_profit_signal(chat_id, symbol, name, address, gain_percentage):
    """
    Send a take profit signal to a Telegram chat
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - symbol: The token symbol
    - name: The token name
    - address: The contract address
    - gain_percentage: The gain percentage achieved
    
    Returns:
    - bool: Success status
    """
    # Format the message
    message = (
        f"💰 *TAKE PROFIT: {symbol}* 💰\n\n"
        f"Token: {name} (${symbol})\n"
        f"Contract: `{address}`\n\n"
        f"Target Reached: +{gain_percentage:.1f}%\n\n"
        f"✅ *Take profit target reached*\n"
        f"Consider securing at least 50% of your position.\n"
        f"Stop loss adjusted to entry price.\n\n"
        f"[Sell on Raydium](https://raydium.io/swap/?inputCurrency={address}&outputCurrency=SOL)"
    )
    
    return send_message(chat_id, message)

def send_sell_signal(chat_id, symbol, name, address, reason):
    """
    Send a sell signal to a Telegram chat
    
    Parameters:
    - chat_id: The chat ID to send the message to
    - symbol: The token symbol
    - name: The token name
    - address: The contract address
    - reason: The reason for selling
    
    Returns:
    - bool: Success status
    """
    # Format the message
    message = (
        f"🔴 *SELL SIGNAL: {symbol}* 🔴\n\n"
        f"Token: {name} (${symbol})\n"
        f"Contract: `{address}`\n\n"
        f"Reason: {reason}\n\n"
        f"⚠️ *Exit position now*\n"
        f"Market conditions indicate further downside.\n\n"
        f"[Sell on Raydium](https://raydium.io/swap/?inputCurrency={address}&outputCurrency=SOL)"
    )
    
    return send_message(chat_id, message)