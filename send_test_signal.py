"""
Send a test buy signal to Telegram with proper formatting

This script sends a properly formatted test signal to your Telegram channel
"""

import os
import sys
import logging
import requests

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get bot token from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
if not BOT_TOKEN:
    from config import TELEGRAM_BOT_TOKEN
    BOT_TOKEN = TELEGRAM_BOT_TOKEN

# Channel to send signals to
CHANNEL_ID = "@coincatcheraibot"

def send_telegram_message(message, parse_mode="Markdown"):
    """Send a message to Telegram"""
    try:
        logger.info(f"Sending message to {CHANNEL_ID}")
        
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        data = {
            "chat_id": CHANNEL_ID,
            "text": message,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True
        }
        
        response = requests.post(url, data=data)
        
        if response.status_code == 200:
            logger.info("Message sent successfully")
            return True
        else:
            error_data = response.json() if response.text else {}
            logger.error(f"Failed to send message: {error_data}")
            return False
    except Exception as e:
        logger.error(f"Error sending message: {e}")
        return False

def main():
    """Main function"""
    # Create a test signal with perfect formatting
    test_message = """🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨

🪙 Pepe Signal ($PEPE)
└`5PnwJaPxE77kVz3AJPKLQJGhNGRfvRzMsrrtTfhVN38Z`

💎 Market Cap: $480,000
🕙 Created: 18.2 hours ago
📈 5min Vol: $25,800

🎯 *Market Cap Target*
Entry —> $480,000
Min. Target —> $2,400,000 (5.0x)
Max. Target —> $7,200,000 (15.0x)

🎲 *Probability Analysis:*
• Bot Confidence: 88%

🤖 *Bullish Analysis:*
• Fresh launch with momentum
• High trading activity
• Growing community interest

⚠️ Risk Level: 🔴🔴⚪⚪⚪

🔄 *Take Profit Target:* +100%
🛑 *Stop Loss:* -10% with -0.5%/min rate

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency=5PnwJaPxE77kVz3AJPKLQJGhNGRfvRzMsrrtTfhVN38Z)"""

    # Send the message
    if send_telegram_message(test_message):
        print("\n✅ Test signal sent successfully!")
    else:
        print("\n❌ Failed to send test signal!")

if __name__ == "__main__":
    main()