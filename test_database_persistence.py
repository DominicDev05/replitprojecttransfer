#!/usr/bin/env python3
"""
Test database persistence for signals and exits.
This is the CRITICAL functionality that was failing.
"""

import os
import sys
from datetime import datetime
from models import db, app, SignalHistory, ExitSignal

def test_signal_history_write():
    """Test writing to signal_history table"""
    print("\n" + "="*80)
    print("TEST: Signal History Database Write")
    print("="*80)
    
    try:
        with app.app_context():
            # Create a test signal
            test_signal = SignalHistory(
                token_address=f"TEST_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                token_name="Test Token Database",
                token_symbol="TESTDB",
                signal_type="LEARNING",
                roi_at_signal=0.0,
                price_at_signal=0.0001,
                market_cap_at_signal=100000,
                monitoring_active=True,
                tp_count=0,
                monitoring_session_id="test-session-db-123"
            )
            
            # Write to database
            db.session.add(test_signal)
            db.session.commit()
            print(f"✅ Signal written to database: {test_signal.token_name}")
            
            # Verify write
            found = db.session.query(SignalHistory).filter_by(
                token_address=test_signal.token_address
            ).first()
            
            if found:
                print(f"✅ Signal verified in database: ID={found.id}")
                print(f"   Token: {found.token_name} ({found.token_symbol})")
                print(f"   Type: {found.signal_type}")
                print(f"   Timestamp: {found.signal_timestamp}")
                return True
            else:
                print("❌ Signal NOT found in database after write!")
                return False
                
    except Exception as e:
        print(f"❌ Signal history write failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_exit_signal_write():
    """Test writing to exit_signals table"""
    print("\n" + "="*80)
    print("TEST: Exit Signal Database Write")
    print("="*80)
    
    try:
        with app.app_context():
            # Create a test exit signal
            test_exit = ExitSignal(
                token_address=f"EXIT_TEST_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                token_name="Test Exit Token",
                token_symbol="EXITDB",
                entry_timestamp=datetime.now(),
                entry_price=0.0001,
                entry_market_cap=150000,
                entry_liquidity=50000,
                entry_signal_type="EARLY_ENTRY",
                entry_conviction_score=7,
                entry_ai_confidence=65.0,
                exit_timestamp=datetime.now(),
                exit_price=0.00013,
                exit_market_cap=195000,
                exit_type="TP_1",
                exit_roi_pct=30.0,
                max_roi_pct=35.5,
                hours_held=2.5,
                outcome_category="WIN"
            )
            
            # Write to database
            db.session.add(test_exit)
            db.session.commit()
            print(f"✅ Exit signal written to database: {test_exit.token_name}")
            
            # Verify write
            found = db.session.query(ExitSignal).filter_by(
                token_address=test_exit.token_address
            ).first()
            
            if found:
                print(f"✅ Exit signal verified in database: ID={found.id}")
                print(f"   Token: {found.token_name} ({found.token_symbol})")
                print(f"   Entry Type: {found.entry_signal_type}")
                print(f"   Exit Type: {found.exit_type}")
                print(f"   ROI: {found.exit_roi_pct}%")
                print(f"   Outcome: {found.outcome_category}")
                return True
            else:
                print("❌ Exit signal NOT found in database after write!")
                return False
                
    except Exception as e:
        print(f"❌ Exit signal write failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_recent_signals_query():
    """Test querying recent signals from database"""
    print("\n" + "="*80)
    print("TEST: Query Recent Signals from Database")
    print("="*80)
    
    try:
        with app.app_context():
            # Query recent signals (last 24 hours)
            from datetime import timedelta
            cutoff = datetime.now() - timedelta(days=1)
            
            recent_signals = db.session.query(SignalHistory).filter(
                SignalHistory.signal_timestamp >= cutoff
            ).order_by(SignalHistory.signal_timestamp.desc()).limit(10).all()
            
            print(f"✅ Found {len(recent_signals)} signals from past 24 hours")
            
            for sig in recent_signals[:5]:
                print(f"   - {sig.token_name} ({sig.signal_type}) at {sig.signal_timestamp}")
            
            return True
            
    except Exception as e:
        print(f"❌ Query failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_ai_learning_data_access():
    """Test that AI can read exit outcomes for learning"""
    print("\n" + "="*80)
    print("TEST: AI Learning Data Access")
    print("="*80)
    
    try:
        with app.app_context():
            # Query exit signals for AI learning
            learning_data = db.session.query(ExitSignal).filter(
                ExitSignal.outcome_category == "WIN"
            ).limit(5).all()
            
            print(f"✅ Found {len(learning_data)} winning exits for AI learning")
            
            if learning_data:
                for exit in learning_data:
                    print(f"   - {exit.token_name}: {exit.exit_roi_pct:.1f}% ROI")
                    print(f"     Entry: {exit.entry_signal_type}, Exit: {exit.exit_type}")
            
            return True
            
    except Exception as e:
        print(f"❌ AI learning data access failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all database persistence tests"""
    print("\n🚀 DATABASE PERSISTENCE TESTING")
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    results = {}
    
    # Run tests
    results['signal_write'] = test_signal_history_write()
    results['exit_write'] = test_exit_signal_write()
    results['query_signals'] = test_recent_signals_query()
    results['ai_learning'] = test_ai_learning_data_access()
    
    # Summary
    print("\n" + "="*80)
    print("📊 TEST SUMMARY")
    print("="*80)
    
    for test_name, passed in results.items():
        emoji = "✅" if passed else "❌"
        status = "PASS" if passed else "FAIL"
        print(f"{emoji} {test_name.replace('_', ' ').title()}: {status}")
    
    passed_count = sum(1 for r in results.values() if r)
    total_count = len(results)
    
    print("\n" + "="*80)
    print(f"Results: {passed_count}/{total_count} tests passed")
    print("="*80)
    
    if passed_count == total_count:
        print("✅ ALL DATABASE PERSISTENCE TESTS PASSED!")
        sys.exit(0)
    else:
        print("❌ SOME TESTS FAILED - Database persistence needs fixing")
        sys.exit(1)

if __name__ == "__main__":
    main()
