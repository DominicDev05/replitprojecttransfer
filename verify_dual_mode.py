#!/usr/bin/env python3
"""
Quick verification of dual-mode system
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from decision_maker import IntelligentDecisionMaker
import datetime

# Create test token with proper timestamp
created_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=120)

# High conviction token for sniper mode
sniper_token = {
    "name": "SniperTest",
    "symbol": "SNIPE",
    "address": "TestAddress",
    "market_cap": 40000,
    "risk_score": 2.0,
    "volume_5min": 35000,
    "age_minutes": 120,
    "created_at": created_time.isoformat(),
    "liquidity_lock": {
        "locked_percentage": 80,
        "burned_percentage": 50,
        "dev_holdings": 5,
        "lock_duration_days": 60,
        "is_safe": True
    },
    "social": {
        "verification_status": "PASS",
        "mention_count_24h": 50,
        "tweet_count": 50,
        "details": {
            "engagement_24h": 5000,
            "user_count": 30,
            "positive_sentiment": 0.8
        }
    }
}

# Early entry token
early_token = {
    "name": "EarlyTest",
    "symbol": "EARLY",
    "address": "TestAddress2",
    "market_cap": 60000,
    "risk_score": 3.0,
    "volume_5min": 32000,
    "age_minutes": 120,
    "created_at": created_time.isoformat(),
    "liquidity_lock": {
        "locked_percentage": 70,
        "burned_percentage": 40,
        "dev_holdings": 8,
        "lock_duration_days": 45,
        "is_safe": True
    },
    "social": {
        "verification_status": "PASS",
        "mention_count_24h": 20,
        "tweet_count": 20,
        "details": {
            "engagement_24h": 2500,
            "user_count": 15,
            "positive_sentiment": 0.7
        }
    }
}

print("=== DUAL-MODE VERIFICATION ===")

decision_maker = IntelligentDecisionMaker()

print("\n1. Testing Sniper Mode Token:")
decision, signal_type, conviction, analysis = decision_maker.make_dual_mode_decision(sniper_token)
print(f"Decision: {decision} | Signal Type: {signal_type} | Conviction: {conviction}/100")

print("\n2. Testing Early Entry Token:")
decision, signal_type, conviction, analysis = decision_maker.make_dual_mode_decision(early_token)
print(f"Decision: {decision} | Signal Type: {signal_type} | Conviction: {conviction}/100")

print("\nDual-mode system verification complete.")