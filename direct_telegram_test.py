#!/usr/bin/env python3
"""
Direct Telegram test using Bot API
"""

import os
import requests
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def send_direct_telegram_signal():
    """Send signal directly using Telegram Bot API"""
    
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not bot_token:
        logger.error("TELEGRAM_BOT_TOKEN not found")
        return False
    
    # Channel ID - using the bot channel
    channel_id = "@coincatcheraibot"
    
    # Create a realistic buy signal message
    message = """🚨 <b>NEW MEMECOIN OPPORTUNITY DETECTED!</b> 🚨

🪙 <b>AI Trump ($AITRUMP)</b>
📐 <code>2RBP6T5vs42bNraMhZZJRrfCy8kjUJ3aYF7aGJGXpump</code>

💎 <b>Market Cap:</b> $45,000
⏱ <b>Created:</b> 8 hours ago
📈 <b>5min Vol:</b> $2,500

🎯 <b>Market Cap Targets</b>
<b>Entry —></b> $45,000
<b>Min Target —></b> $90,000 (2x)
<b>Max Target —></b> $315,000 (7x)

🧠 <b>Conviction Score:</b> 87/100

🤖 <b>Bullish Analysis:</b>
• 📡 Growing buzz: 25+ social mentions
• 🔥 Matches current AI/Trump trend
• ⚡ Early stage: 8 hours old
• 🔒 Strong liquidity lock (85%)

⚠️ <b>Risk Level:</b> 🔴🔴⚪⚪⚪

💰 <a href="https://raydium.io/swap/?inputCurrency=SOL&outputCurrency=2RBP6T5vs42bNraMhZZJRrfCy8kjUJ3aYF7aGJGXpump">Buy on Raydium</a>"""
    
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    
    payload = {
        "chat_id": channel_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    
    try:
        logger.info(f"Sending test signal to {channel_id}...")
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code == 200:
            logger.info("✅ Test signal sent successfully!")
            logger.info("Check your Telegram channel @coincatcheraibot")
            return True
        else:
            logger.error(f"❌ Failed: {response.status_code}, {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    send_direct_telegram_signal()