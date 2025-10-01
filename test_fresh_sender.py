#!/usr/bin/env python3
"""
Test script for fresh telegram sender
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fresh_telegram_sender import send_telegram_signal

# Test token data
test_token = {
    'name': 'TEST TOKEN - Fresh Sender v3.0',
    'symbol': 'TEST',
    'address': 'TESTxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx',
    'market_cap': 150000,
    'volume_5min': 50000,
    'liquidity': 75000,
    'age_hours': 2.5,
    'risk_level': 3
}

test_reasoning = """🧪 TEST SIGNAL - Verifying Fresh Sender v3.0

This is a test message to confirm:
✅ Correct formatting (2 hours ago, not 2.5000...)
✅ Correct multipliers (5.5x and 11.5x)
✅ AI Confidence display working
✅ Version stamp appears: [✅ FRESH v3.0 ACTIVE]

If you see this message with all items above correct, the system is working! 🎯"""

print("🚀 Sending test signal to new channel...")
print(f"📡 Channel ID: {os.environ.get('TELEGRAM_CHANNEL_ID', 'NOT SET')}")
print(f"🤖 Bot Token: {'SET' if os.environ.get('TELEGRAM_BOT_TOKEN') else 'NOT SET'}")
print()

# Send BUY signal test
success = send_telegram_signal(
    token_data=test_token,
    signal_type="BUY",
    ai_confidence=75,
    ai_reasoning=test_reasoning
)

if success:
    print("✅ Test signal sent successfully!")
    print("📱 Check your new Telegram channel (2949350483)")
else:
    print("❌ Test signal failed - check logs above")
