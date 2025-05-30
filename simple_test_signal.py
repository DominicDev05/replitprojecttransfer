#!/usr/bin/env python3
"""
Simple Test Signal using requests

This script sends a test signal using the Telegram Bot API directly.
"""

import os
import requests
import json

def send_test_signal():
    """Send a test signal using Telegram Bot API"""
    
    # Get credentials
    bot_token = os.environ.get('TELEGRAM_BOT_TOKEN')
    
    if not bot_token:
        print("❌ TELEGRAM_BOT_TOKEN not found in environment")
        return False
    
    # Try the channel from your screenshot
    channel_id = "@coincatcheraibot"
    
    # Create test message matching your format
    message = """🚨 *TEST SIGNAL - SYSTEM CHECK* 🚨

🪙 Test Token ($TEST)
└`TestTokenAddress123456789ABCDEF`

💎 Market Cap: $125,000
🕙 Created: 6.5 hours ago
📈 5min Vol: $2,500

🎯 *Market Cap Target*
Entry —> $125,000
Min. Target —> $437,500 (3.5x)
Max. Target —> $1,000,000 (8.0x)

🎲 *Probability Analysis:*
• Bot Confidence: 75%

🤖 *Bullish Analysis:*
• System test signal
• Verifying Telegram connectivity
• All components operational

⚠️ Risk Level: 🔴🔴⚪⚪⚪

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency=TestTokenAddress123456789ABCDEF)"""

    # Send using Bot API
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    
    payload = {
        "chat_id": channel_id,
        "text": message,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True
    }
    
    try:
        print(f"Sending test signal to {channel_id}...")
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code == 200:
            print("✅ Test signal sent successfully!")
            return True
        else:
            print(f"❌ Failed to send signal: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error sending signal: {e}")
        return False

if __name__ == "__main__":
    send_test_signal()