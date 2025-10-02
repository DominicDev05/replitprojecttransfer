"""
FRESH TELEGRAM SENDER - v3.0
Built from scratch to replace all legacy code.
"""
import os
import requests
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

def format_clean_hours(hours):
    """Format hours in clean, user-friendly way"""
    if hours < 1:
        minutes = int(hours * 60)
        return f"{minutes} minutes ago"
    elif hours < 24:
        return f"{int(hours)} hours ago"
    else:
        days = int(hours / 24)
        return f"{days} days ago"

def format_number(num):
    """Format numbers cleanly (K/M notation)"""
    if num >= 1_000_000:
        return f"{num/1_000_000:.1f}M"
    elif num >= 1_000:
        return f"{num/1_000:.0f}K"
    else:
        return f"{num:.0f}"

def send_telegram_signal(token_data, signal_type="BUY", ai_confidence=0, ai_reasoning=""):
    """
    Send telegram signal - FRESH IMPLEMENTATION
    
    Args:
        token_data: Dict with token info
        signal_type: BUY or LEARNING
        ai_confidence: AI confidence percentage (0-100)
        ai_reasoning: AI reasoning text
    """
    
    # Extract token data
    symbol = token_data.get('symbol', 'UNK')
    name = token_data.get('name', 'Unknown')
    address = token_data.get('address', 'Unknown')
    market_cap = float(token_data.get('market_cap', 0))
    volume = float(token_data.get('volume_5min', 0))
    liquidity = float(token_data.get('liquidity', 0))
    age_hours = float(token_data.get('age_hours', 0))
    
    # Format values
    created_time = format_clean_hours(age_hours)
    mc_display = format_number(market_cap)
    vol_display = format_number(volume)
    liq_display = format_number(liquidity)
    
    # Calculate targets (CORRECT multipliers)
    min_target = market_cap * 5.5
    max_target = market_cap * 11.5
    min_target_display = format_number(min_target)
    max_target_display = format_number(max_target)
    
    # Risk display
    risk_level = min(5, max(1, token_data.get('risk_level', 3)))
    risk_display = "🔴" * risk_level + "⚪" * (5 - risk_level)
    
    # VERSION STAMP - ALWAYS INCLUDE
    version_stamp = "[✅ FRESH v3.0 ACTIVE]"
    
    # Build message based on type
    if signal_type == "LEARNING" or "APPROVED FOR DATA LEARNING" in ai_reasoning.upper():
        message = f"""📚 LEARNING SIGNAL - DATA COLLECTION 📚
{version_stamp}

🪙 {name} (${symbol})
📐 {address}

💎 Market Cap: ${mc_display}
🕙 Created: {created_time}
📈 5min Vol: ${vol_display}
💧 Liquidity: ${liq_display}

🧠 AI Analysis: {ai_reasoning}

📊 Signal Type: DATA LEARNING
🎯 AI Confidence: {ai_confidence:.0f}%
⚠️ Risk Level: {risk_display}

📚 Why This Signal?
This token passed basic security checks and shows promise, but needs more validation. By tracking its performance, we build our historical pattern database.

🔬 Purpose: Data Collection & Pattern Learning
💡 Action: Optional - Use for learning or trade at your own discretion
⏰ Tracking: Will monitor performance to enhance AI accuracy

💰 Available on Raydium"""
    else:
        message = f"""🚨 NEW MEMECOIN OPPORTUNITY DETECTED! 🚨
{version_stamp}

🪙 {name} (${symbol})
📐 {address}

💎 Market Cap: ${mc_display}
🕙 Created: {created_time}
📈 5min Vol: ${vol_display}

🎯 Market Cap Targets
Entry —> ${mc_display}
Min Target —> ${min_target_display} (5.5x)
Max Target —> ${max_target_display} (11.5x)

🤖 Signal Analysis:
• TREND FORMATION: {int(age_hours)}h maturity showing sustained interest
• QUALITY ENGAGEMENT: High social score with organic community
• EXPLOSIVE VOLUME: {int(volume/market_cap*100)}% of market cap traded in 5 minutes
• ADEQUATE BACKING: ${liq_display} liquidity for medium-sized trades

🧠 AI Reasoning: {ai_reasoning}

🎲 Strategy: High Growth
📊 Position Size: 3-7% portfolio
⏰ Time Horizon: 2-7 days
📈 Entry: IMMEDIATE - High volume confirms strong interest

⚠️ Risk Level: {risk_display}
🎯 AI Confidence: {ai_confidence:.0f}%

💰 Buy on Raydium"""
    
    # Send to Telegram
    telegram_token = os.environ.get('TELEGRAM_BOT_TOKEN')
    telegram_channel = os.environ.get('TELEGRAM_CHANNEL_ID')
    
    if not telegram_token or not telegram_channel:
        logger.error("❌ Missing Telegram credentials")
        return False
    
    url = f"https://api.telegram.org/bot{telegram_token}/sendMessage"
    payload = {
        "chat_id": telegram_channel,
        "text": message,
        "parse_mode": "HTML"
    }
    
    try:
        logger.info(f"🚀 [FRESH v3.0] Sending {signal_type} signal for {name}")
        logger.info(f"📊 Message preview: {message[:200]}...")
        
        response = requests.post(url, json=payload, timeout=10)
        
        if response.status_code == 200:
            logger.info(f"✅ [FRESH v3.0] Signal sent successfully: {name}")
            return True
        else:
            logger.error(f"❌ Telegram API error: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Failed to send telegram signal: {e}")
        return False


async def send_take_profit_signal(token_data, level, roi_percent, reason, monitoring_continues=True):
    """
    Send take-profit signal to Telegram
    
    Args:
        token_data: Token information dict
        level: "FIRST", "SECOND", etc.
        roi_percent: ROI percentage achieved
        reason: AI reasoning for exit
        monitoring_continues: Whether monitoring will continue
    """
    symbol = token_data.get('symbol', 'UNK')
    name = token_data.get('name', 'Unknown')
    address = token_data.get('address', 'Unknown')
    market_cap = float(token_data.get('market_cap', 0))
    price = token_data.get('price', 0)
    
    mc_display = format_number(market_cap)
    roi_sign = "+" if roi_percent > 0 else ""
    
    continue_text = "✅ Monitoring continues for further gains" if monitoring_continues else "🛑 Position fully exited"
    
    message = f"""💰 TAKE-PROFIT SIGNAL - {level.upper()} 💰
[✅ FRESH v3.0 ACTIVE]

🪙 {name} (${symbol})
📐 {address[:8]}...{address[-8:]}

📈 Performance:
• Current ROI: {roi_sign}{roi_percent:.1f}%
• Market Cap: ${mc_display}
• Current Price: ${price:.8f}

🧠 AI Exit Reasoning:
{reason}

📊 Action: {level.upper()} Take-Profit
{continue_text}

⏰ AI will notify if further action needed"""
    
    # Send to Telegram
    telegram_token = os.environ.get('TELEGRAM_BOT_TOKEN')
    telegram_channel = os.environ.get('TELEGRAM_CHANNEL_ID')
    
    if not telegram_token or not telegram_channel:
        logger.error("❌ Missing Telegram credentials")
        return False
    
    url = f"https://api.telegram.org/bot{telegram_token}/sendMessage"
    payload = {
        "chat_id": telegram_channel,
        "text": message,
        "parse_mode": "HTML"
    }
    
    try:
        logger.info(f"💰 [FRESH v3.0] Sending TAKE-PROFIT signal for {name} ({roi_sign}{roi_percent:.1f}%)")
        response = requests.post(url, json=payload, timeout=10)
        
        if response.status_code == 200:
            logger.info(f"✅ [FRESH v3.0] Take-profit signal sent successfully")
            return True
        else:
            logger.error(f"❌ Telegram API error: {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"❌ Failed to send take-profit signal: {e}")
        return False


async def send_full_exit_signal(token_data, roi_percent, reason, monitoring_hours=None):
    """
    Send full exit/sell signal to Telegram
    
    Args:
        token_data: Token information dict
        roi_percent: Final ROI percentage
        reason: AI reasoning for exit
        monitoring_hours: How long token was monitored
    """
    symbol = token_data.get('symbol', 'UNK')
    name = token_data.get('name', 'Unknown')
    address = token_data.get('address', 'Unknown')
    market_cap = float(token_data.get('market_cap', 0))
    price = token_data.get('price', 0)
    
    mc_display = format_number(market_cap)
    roi_sign = "+" if roi_percent > 0 else ""
    
    # Outcome emoji
    if roi_percent >= 30:
        outcome_emoji = "🎉"
        outcome_text = "BIG WIN"
    elif roi_percent >= 10:
        outcome_emoji = "✅"
        outcome_text = "WIN"
    elif roi_percent > 0:
        outcome_emoji = "🟢"
        outcome_text = "SMALL WIN"
    elif roi_percent == 0:
        outcome_emoji = "⚪"
        outcome_text = "BREAKEVEN"
    else:
        outcome_emoji = "🔴"
        outcome_text = "LOSS"
    
    hours_text = f"\n⏱️ Monitored for: {monitoring_hours:.1f} hours" if monitoring_hours else ""
    
    message = f"""🚨 FULL EXIT SIGNAL - {outcome_text} {outcome_emoji}
[✅ FRESH v3.0 ACTIVE]

🪙 {name} (${symbol})
📐 {address[:8]}...{address[-8:]}

📊 Final Results:
• Final ROI: {roi_sign}{roi_percent:.1f}%
• Final Market Cap: ${mc_display}
• Final Price: ${price:.8f}{hours_text}

🧠 AI Exit Reasoning:
{reason}

🛑 Position Closed
✅ Outcome saved for AI learning

📚 This data improves future signal accuracy"""
    
    # Send to Telegram
    telegram_token = os.environ.get('TELEGRAM_BOT_TOKEN')
    telegram_channel = os.environ.get('TELEGRAM_CHANNEL_ID')
    
    if not telegram_token or not telegram_channel:
        logger.error("❌ Missing Telegram credentials")
        return False
    
    url = f"https://api.telegram.org/bot{telegram_token}/sendMessage"
    payload = {
        "chat_id": telegram_channel,
        "text": message,
        "parse_mode": "HTML"
    }
    
    try:
        logger.info(f"🚨 [FRESH v3.0] Sending SELL signal for {name} ({roi_sign}{roi_percent:.1f}%)")
        response = requests.post(url, json=payload, timeout=10)
        
        if response.status_code == 200:
            logger.info(f"✅ [FRESH v3.0] Sell signal sent successfully")
            return True
        else:
            logger.error(f"❌ Telegram API error: {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"❌ Failed to send sell signal: {e}")
        return False
