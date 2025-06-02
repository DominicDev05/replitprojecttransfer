#!/usr/bin/env python3
"""
Test Telegram messaging for both signal types
"""

from reliable_telegram_sender import send_buy_signal
import datetime

# Create test tokens for both signal types
created_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=2)

# Sniper mode test token
sniper_token = {
    "name": "Sniper Test Token",
    "symbol": "SNIPE",
    "address": "TestSniperAddress123456789",
    "market_cap": 45000,
    "risk_score": 2.0,
    "volume_5min": 40000,
    "signal_type": "sniper",  # This determines the header
    "conviction_score": 87,
    "created_at": created_time.isoformat(),
    "liquidity_lock": {
        "locked_percentage": 85,
        "burned_percentage": 55,
        "dev_holdings": 4,
        "lock_duration_days": 90,
        "is_safe": True
    },
    "social": {
        "verification_status": "PASS",
        "mention_count_24h": 45,
        "details": {
            "engagement_24h": 4500,
            "user_count": 25,
            "positive_sentiment": 0.85
        }
    }
}

# Early entry test token
early_token = {
    "name": "Early Entry Test Token",
    "symbol": "EARLY",
    "address": "TestEarlyAddress123456789",
    "market_cap": 65000,
    "risk_score": 3.2,
    "volume_5min": 32000,
    "signal_type": "early_entry",  # This determines the header
    "conviction_score": 76,
    "created_at": created_time.isoformat(),
    "liquidity_lock": {
        "locked_percentage": 70,
        "burned_percentage": 45,
        "dev_holdings": 8,
        "lock_duration_days": 60,
        "is_safe": True
    },
    "social": {
        "verification_status": "PASS",
        "mention_count_24h": 22,
        "details": {
            "engagement_24h": 2200,
            "user_count": 14,
            "positive_sentiment": 0.75
        }
    }
}

print("=== TESTING DUAL-MODE TELEGRAM MESSAGING ===")

print("\n1. Testing Sniper Mode Message:")
print("Header should be: 🚨 *NEW SNIPER OPPORTUNITY!* 🚨")
success = send_buy_signal(sniper_token)
print(f"Sniper message sent: {'✅ Success' if success else '❌ Failed'}")

print("\n2. Testing Early Entry Mode Message:")
print("Header should be: 🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨")
success = send_buy_signal(early_token)
print(f"Early entry message sent: {'✅ Success' if success else '❌ Failed'}")

print("\n=== DUAL-MODE TELEGRAM TEST COMPLETE ===")