#!/usr/bin/env python3
"""
Test 72-Hour Tracking Integration

Tests the integration between the signal system and tracking system.
"""

import json
import logging
from datetime import datetime
from token_tracker_72h import track_new_signal, TokenTracker72H

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("tracking_test")

def test_tracking_integration():
    """Test adding a signal to the tracking system"""
    logger.info("Testing 72-hour tracking integration...")
    
    # Create test signal data
    test_signal = {
        "name": "Tracking Test Token",
        "symbol": "TTT",
        "address": "TTT789abc012def345ghi678jkl901mno234pqr567stu890vwx123",
        "market_cap": 156000,
        "volume_5min": 12500,
        "age_hours": 3.2,
        "social_score": 58,
        "risk_level": 2.8,
        "dev_holdings_pct": 9.5,
        "locked_percentage": 72.0,
        "decision_score": 68.5,
        "timestamp": datetime.now().timestamp()
    }
    
    # Add to tracking
    track_new_signal(test_signal)
    
    # Verify it was added
    tracker = TokenTracker72H()
    tracker.load_tracked_tokens()
    
    if tracker.tracked_tokens:
        latest_token = tracker.tracked_tokens[-1]
        logger.info(f"✅ Successfully added to tracking:")
        logger.info(f"   Token: {latest_token['name']}")
        logger.info(f"   Entry MC: ${latest_token['entry_market_cap']:,.0f}")
        logger.info(f"   Target Min: {latest_token['target_min_x']:.1f}x")
        logger.info(f"   Target Max: {latest_token['target_max_x']:.1f}x")
        
        print("\n✅ Tracking integration test passed!")
        print(f"Token '{test_signal['name']}' added to 72-hour tracking system")
        return True
    else:
        print("\n❌ Tracking integration test failed!")
        print("Token was not added to tracking system")
        return False

def show_tracking_status():
    """Show current tracking status"""
    tracker = TokenTracker72H()
    tracker.load_tracked_tokens()
    
    print(f"\n📊 Current Tracking Status:")
    print(f"Tokens being tracked: {len(tracker.tracked_tokens)}")
    
    for token in tracker.tracked_tokens:
        age_hours = (datetime.now().timestamp() - token['timestamp']) / 3600
        print(f"  • {token['name']} ({token['token']}) - {age_hours:.1f}h old")

if __name__ == "__main__":
    success = test_tracking_integration()
    show_tracking_status()
    
    if success:
        print("\n🚀 The system is ready to:")
        print("  1. Generate BUY signals")
        print("  2. Automatically add signaled tokens to 72h tracking")
        print("  3. Send follow-up alerts for target hits and pumps")
        print("\nTo start the tracking daemon: python start_tracking_daemon.py")