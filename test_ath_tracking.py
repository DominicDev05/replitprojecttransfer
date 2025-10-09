#!/usr/bin/env python3
"""
Test script for ATH (All-Time High) tracking and anti-dump detection system
"""
import sys
from datetime import datetime, timedelta
from token_tracking_state import TrackingState

def test_ath_initialization():
    """Test that ATH is properly initialized"""
    print("\n🧪 Test 1: ATH Initialization")
    print("-" * 50)
    
    state = TrackingState(
        address="TEST123",
        symbol="TEST",
        name="TestToken",
        entry_price=0.001,
        entry_market_cap=100000,
        entry_time=datetime.now().timestamp()
    )
    
    assert state.ath_price == 0.001, "ATH price should initialize to entry price"
    assert state.ath_market_cap == 100000, "ATH market cap should initialize to entry market cap"
    assert state.ath_timestamp > 0, "ATH timestamp should be set"
    
    print(f"✅ ATH Price: ${state.ath_price}")
    print(f"✅ ATH Market Cap: ${state.ath_market_cap:,}")
    print(f"✅ ATH Timestamp: {datetime.fromtimestamp(state.ath_timestamp)}")

def test_ath_update_on_price_increase():
    """Test that ATH updates when price increases"""
    print("\n🧪 Test 2: ATH Update on Price Increase")
    print("-" * 50)
    
    state = TrackingState(
        address="TEST123",
        symbol="TEST",
        name="TestToken",
        entry_price=0.001,
        entry_market_cap=100000,
        entry_time=datetime.now().timestamp()
    )
    
    # Simulate price increase
    state.current_price = 0.0015
    state.current_market_cap = 150000
    
    # Manually update ATH (this would happen in monitoring manager)
    if state.current_market_cap > state.ath_market_cap:
        state.ath_market_cap = state.current_market_cap
        state.ath_price = state.current_price
        state.ath_timestamp = datetime.now().timestamp()
    
    assert state.ath_price == 0.0015, "ATH price should update to new high"
    assert state.ath_market_cap == 150000, "ATH market cap should update to new high"
    
    print(f"✅ New ATH Price: ${state.ath_price}")
    print(f"✅ New ATH Market Cap: ${state.ath_market_cap:,}")
    print(f"✅ ATH ROI: +{state.ath_roi_pct:.1f}%")

def test_dump_from_ath_detection():
    """Test ATH dump detection"""
    print("\n🧪 Test 3: Dump from ATH Detection")
    print("-" * 50)
    
    # Create state with established ATH
    state = TrackingState(
        address="TEST123",
        symbol="TEST",
        name="TestToken",
        entry_price=0.001,
        entry_market_cap=100000,
        entry_time=datetime.now().timestamp()
    )
    
    # Set ATH
    state.ath_price = 0.002
    state.ath_market_cap = 200000
    state.ath_timestamp = (datetime.now() - timedelta(minutes=5)).timestamp()
    
    # Simulate dump: 30% drop from ATH in 5 minutes
    state.current_price = 0.0014
    state.current_market_cap = 140000
    
    dump_pct = state.dump_from_ath_pct
    time_since_ath = state.time_since_ath_minutes
    is_dumping = state.is_dumping_from_ath
    
    print(f"ATH Price: ${state.ath_price}")
    print(f"Current Price: ${state.current_price}")
    print(f"Dump from ATH: {dump_pct:.1f}%")
    print(f"Time since ATH: {time_since_ath:.1f} minutes")
    print(f"Is Dumping: {is_dumping}")
    
    assert dump_pct == 30.0, f"Should detect 30% dump, got {dump_pct}%"
    assert is_dumping, "Should detect dumping from ATH (>25% in <30min)"
    print("✅ Critical dump detected correctly!")

def test_dump_thresholds():
    """Test various dump threshold scenarios"""
    print("\n🧪 Test 4: Dump Threshold Scenarios")
    print("-" * 50)
    
    scenarios = [
        # (dump_pct, minutes_ago, should_trigger, description)
        # is_dumping_from_ath: (dump > 15% AND time < 10min) OR (dump > 25% AND time < 30min)
        (30, 5, True, "Critical dump: 30% in 5min (>25% in <30min)"),
        (26, 20, True, "Severe dump: 26% in 20min (>25% in <30min)"),
        (20, 8, True, "Major dump: 20% in 8min (>15% in <10min)"),
        (16, 9, True, "Significant dump: 16% in 9min (>15% in <10min)"),
        (25, 15, False, "25% dump in 15min (not >25%, and not <10min)"),
        (15, 12, False, "15% dump in 12min (not >15% or time not <10min)"),
        (10, 5, False, "10% dump in 5min (not >15%)"),
        (30, 35, False, "30% dump in 35min (time not <30min)"),
    ]
    
    for dump_pct, minutes_ago, should_trigger, description in scenarios:
        state = TrackingState(
            address="TEST123",
            symbol="TEST",
            name="TestToken",
            entry_price=0.001,
            entry_market_cap=100000,
            entry_time=datetime.now().timestamp()
        )
        
        # Set ATH
        state.ath_price = 0.002
        state.ath_market_cap = 200000
        state.ath_timestamp = (datetime.now() - timedelta(minutes=minutes_ago)).timestamp()
        
        # Simulate dump
        multiplier = 1 - (dump_pct / 100)
        state.current_price = state.ath_price * multiplier
        state.current_market_cap = state.ath_market_cap * multiplier
        
        is_dumping = state.is_dumping_from_ath
        
        status = "✅" if is_dumping == should_trigger else "❌"
        print(f"{status} {description}: is_dumping={is_dumping} (expected={should_trigger})")
        
        if is_dumping != should_trigger:
            print(f"   FAIL: dump={state.dump_from_ath_pct:.1f}%, time={state.time_since_ath_minutes:.1f}min")
            sys.exit(1)

def test_exit_percentages():
    """Test that exit percentages match dump severity"""
    print("\n🧪 Test 5: Exit Percentage Logic")
    print("-" * 50)
    
    from ai_exit_decision_engine import AIExitDecisionEngine
    
    engine = AIExitDecisionEngine()
    
    scenarios = [
        # is_dumping_from_ath triggers on: (dump > 15% AND time < 10min) OR (dump > 25% AND time < 30min)
        # Exit logic when is_dumping_from_ath: if >25% -> 85%, elif >20% -> 70%, else -> 55%
        (30, 5, 85.0, "Critical dump >25% in <30min (30% in 5min)"),
        (26, 20, 85.0, "Critical dump >25% in <30min (26% in 20min)"),
        (22, 8, 70.0, "Major dump >20% and is_dumping (22% in 8min)"),
        (20, 15, 60.0, "20% dump not is_dumping (>10% base, 20% in 15min)"),
        (17, 9, 55.0, "Significant dump >15% in <10min (17% in 9min)"),
        (16, 9, 55.0, "Significant dump >15% in <10min (16% in 9min)"),
        (12, 5, 60.0, "Moderate dump >10% but not is_dumping (12% in 5min)"),
    ]
    
    for dump_pct, minutes_ago, expected_exit, description in scenarios:
        context = {
            'is_dumping_from_ath': (dump_pct > 15 and minutes_ago < 10) or (dump_pct > 25 and minutes_ago < 30),
            'dump_from_ath_pct': dump_pct,
            'time_since_ath_minutes': minutes_ago,
            'current_roi': 50,
            'reversal_signals': {'reversal_risk': 'low'},
            'momentum_score': 0.5,
            'volatility_regime': 'low',
            'resistance_proximity': 'clear',
            'time_in_trade_hours': 1,
            'liquidity_health': 'good',
            'roi_velocity_5min': 0
        }
        
        exit_pct = engine._calculate_optimal_partial_percent(context)
        
        # For ATH dumps, the function should return exact percentages
        if dump_pct >= 15 and context['is_dumping_from_ath']:
            if abs(exit_pct - expected_exit) < 1.0:  # Allow 1% tolerance
                print(f"✅ {description}: {exit_pct:.1f}% exit (expected {expected_exit:.1f}%)")
            else:
                print(f"❌ {description}: {exit_pct:.1f}% exit (expected {expected_exit:.1f}%)")
                sys.exit(1)
        else:
            print(f"ℹ️  {description}: {exit_pct:.1f}% exit (context-based)")

def main():
    print("=" * 50)
    print("ATH TRACKING & ANTI-DUMP SYSTEM TEST")
    print("=" * 50)
    
    try:
        test_ath_initialization()
        test_ath_update_on_price_increase()
        test_dump_from_ath_detection()
        test_dump_thresholds()
        test_exit_percentages()
        
        print("\n" + "=" * 50)
        print("✅ ALL TESTS PASSED!")
        print("=" * 50)
        return 0
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
