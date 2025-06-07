#!/usr/bin/env python3
"""
Emergency Warning System - Send immediate alert about compromised token
"""

import os
import asyncio
from telegram import Bot
from telegram.error import TelegramError

async def send_emergency_warning():
    """Send emergency warning about Memes In My Folder token"""
    
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not bot_token:
        print("❌ No Telegram bot token found")
        return False
    
    bot = Bot(token=bot_token)
    
    warning_message = """
🚨 EMERGENCY SECURITY ALERT 🚨

❌ DO NOT BUY: "Memes In My Folder" (FOLDER)
Address: 2ncDNfXXEaZPW17jnYNtgq7NiVwPSgymkgbRn4xckGmp

⚠️ CONFIRMED RUG PULL:
• Real liquidity: $1 (not $75K as reported)
• System security failure detected
• 100% loss risk for buyers

🛡️ SYSTEM STATUS:
• Discovery pipeline under emergency review
• Enhanced security measures implemented
• All signals require additional verification

🔍 VERIFY ALL TOKENS:
Always check real liquidity on DexScreener before buying any token, regardless of signal source.

Sorry for this critical security incident. Your safety is our priority.
"""
    
    try:
        # Send to main channel
        await bot.send_message(
            chat_id="@coincatcheraibot",
            text=warning_message,
            parse_mode='HTML'
        )
        print("✅ Emergency warning sent successfully")
        return True
        
    except TelegramError as e:
        print(f"❌ Failed to send emergency warning: {e}")
        return False

if __name__ == "__main__":
    asyncio.run(send_emergency_warning())