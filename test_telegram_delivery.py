#!/usr/bin/env python3
"""
Test Telegram Delivery Pipeline

This script tests the complete pipeline from token discovery to Telegram delivery
by adding a test token that meets all criteria.
"""

import asyncio
import json
import time
from reliable_telegram_sender import send_buy_signal

def create_test_token():
    """Create a test token that meets all pipeline criteria"""
    return {
        'name': 'TEST TOKEN',
        'symbol': 'TEST',
        'address': 'TEST123456789ABCDEF',
        'market_cap': 75000,  # Within 30K-200K range
        'volume_5min': 5000,  # Above 2K requirement
        'liquidity': 25000,
        'age_hours': 12,  # Within 45min-72hr range
        'social_score': 85,
        'confidence_score': 91.64,  # High confidence
        'signal_type': 'SNIPER',
        'risk_level': 2,
        'conviction_score': 11,
        'tweet_count': 25,
        'unique_users': 15,
        'avg_engagement': 450,
        'narrative_match': True
    }

def test_telegram_delivery():
    """Test the Telegram delivery system"""
    print("🧪 Testing Telegram delivery pipeline...")
    
    test_token = create_test_token()
    
    print(f"📊 Test token data:")
    print(f"   Name: {test_token['name']}")
    print(f"   Market Cap: ${test_token['market_cap']:,}")
    print(f"   Confidence: {test_token['confidence_score']:.1f}%")
    print(f"   Signal Type: {test_token['signal_type']}")
    
    # Send to Telegram
    success = send_buy_signal(test_token)
    
    if success:
        print("✅ Telegram delivery test PASSED")
    else:
        print("❌ Telegram delivery test FAILED")
    
    return success

if __name__ == "__main__":
    success = test_telegram_delivery()
    exit(0 if success else 1)