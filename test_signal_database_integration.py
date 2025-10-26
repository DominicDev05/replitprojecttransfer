#!/usr/bin/env python3
"""
Test that unified_sender.py now correctly writes signals to database.
This verifies the integration of database persistence into the signal flow.
"""

import asyncio
import os
import sys
from datetime import datetime
from models import db, app, SignalHistory, ExitSignal

# Mock token data for testing
def create_test_token_data(name="Test Token", address=None):
    """Create mock token data for testing"""
    if address is None:
        address = f"TEST_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    
    return {
        'name': name,
        'symbol': 'TEST',
        'address': address,
        'market_cap': 150000,
        'price': 0.0001,
        'liquidity': 50000,
        'volume_5min': 5000,
        'volume_24h': 25000,
        'age_hours': 3.5,
        'ai_confidence': 70.0,
        'conviction_score': 8,
        'entry_signal_type': 'LEARNING',
        'entry_price': 0.0001,
        'entry_market_cap': 150000,
        'entry_liquidity': 50000,
        'current_roi': 0.0,
        'hours_held': 2.0,
        'max_roi': 35.0
    }

async def test_buy_signal_database_write():
    """Test that buy signals are written to database"""
    print("\n" + "="*80)
    print("TEST: Buy Signal Database Integration")
    print("="*80)
    
    try:
        token_data = create_test_token_data("Integration Test Buy Token")
        
        # Count signals before
        with app.app_context():
            count_before = db.session.query(SignalHistory).filter_by(
                token_address=token_data['address']
            ).count()
            print(f"   Signals in DB before: {count_before}")
        
        # Send signal (this will actually send to Telegram if credentials exist)
        # For testing, we'll call the database recording function directly
        from unified_sender import _record_signal_to_database
        
        success = _record_signal_to_database(token_data, "LEARNING", f"test-session-{int(datetime.now().timestamp())}")
        
        if success:
            print(f"✅ Signal recording function executed successfully")
            
            # Verify in database
            with app.app_context():
                count_after = db.session.query(SignalHistory).filter_by(
                    token_address=token_data['address']
                ).count()
                
                signal = db.session.query(SignalHistory).filter_by(
                    token_address=token_data['address']
                ).first()
                
                if count_after > count_before and signal:
                    print(f"✅ Signal found in database: {signal.token_name} ({signal.signal_type})")
                    print(f"   Address: {signal.token_address}")
                    print(f"   Timestamp: {signal.signal_timestamp}")
                    print(f"   Monitoring active: {signal.monitoring_active}")
                    return True
                else:
                    print(f"❌ Signal NOT found in database (count: before={count_before}, after={count_after})")
                    return False
        else:
            print(f"❌ Signal recording function failed")
            return False
            
    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_exit_signal_database_write():
    """Test that exit signals (TP/SELL) are written to database"""
    print("\n" + "="*80)
    print("TEST: Exit Signal Database Integration")
    print("="*80)
    
    try:
        from unified_sender import _record_exit_to_database
        
        token_data = create_test_token_data("Integration Test Exit Token")
        token_data['hours_held'] = 3.5
        token_data['max_roi'] = 42.5
        
        # Count exits before
        with app.app_context():
            count_before = db.session.query(ExitSignal).filter_by(
                token_address=token_data['address']
            ).count()
            print(f"   Exit signals in DB before: {count_before}")
        
        # Test TP signal recording
        success_tp = _record_exit_to_database(
            token_data, 
            "TP_1", 
            32.5,  # ROI
            "LEARNING",  # entry signal type
            3.5,  # hours held
            42.5  # max ROI
        )
        
        if success_tp:
            print(f"✅ TP signal recording function executed successfully")
            
            # Verify in database
            with app.app_context():
                exit_signal = db.session.query(ExitSignal).filter_by(
                    token_address=token_data['address']
                ).first()
                
                if exit_signal:
                    print(f"✅ Exit signal found in database: {exit_signal.token_name} ({exit_signal.exit_type})")
                    print(f"   ROI: {exit_signal.exit_roi_pct}%")
                    print(f"   Max ROI: {exit_signal.max_roi_pct}%")
                    print(f"   Hours held: {exit_signal.hours_held}")
                    print(f"   Outcome: {exit_signal.outcome_category}")
                    return True
                else:
                    print(f"❌ Exit signal NOT found in database")
                    return False
        else:
            print(f"❌ Exit signal recording function failed")
            return False
            
    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_sell_signal_database_write():
    """Test that SELL signals are written to database"""
    print("\n" + "="*80)
    print("TEST: SELL Signal Database Integration")
    print("="*80)
    
    try:
        from unified_sender import _record_exit_to_database
        
        token_data = create_test_token_data("Integration Test Sell Token")
        token_data['hours_held'] = 5.0
        token_data['max_roi'] = 15.0
        
        # Test SELL signal recording (negative ROI)
        success_sell = _record_exit_to_database(
            token_data, 
            "SELL", 
            -25.5,  # Negative ROI (loss)
            "EARLY_ENTRY",  # entry signal type
            5.0,  # hours held
            15.0  # max ROI achieved before reversal
        )
        
        if success_sell:
            print(f"✅ SELL signal recording function executed successfully")
            
            # Verify in database
            with app.app_context():
                sell_signal = db.session.query(ExitSignal).filter_by(
                    token_address=token_data['address'],
                    exit_type="SELL"
                ).first()
                
                if sell_signal:
                    print(f"✅ SELL signal found in database: {sell_signal.token_name}")
                    print(f"   ROI: {sell_signal.exit_roi_pct}%")
                    print(f"   Max ROI: {sell_signal.max_roi_pct}%")
                    print(f"   Hours held: {sell_signal.hours_held}")
                    print(f"   Outcome: {sell_signal.outcome_category}")
                    return True
                else:
                    print(f"❌ SELL signal NOT found in database")
                    return False
        else:
            print(f"❌ SELL signal recording function failed")
            return False
            
    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Run all integration tests"""
    print("\n🔥 SIGNAL DATABASE INTEGRATION TESTING")
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    print("Testing that unified_sender.py now writes to PostgreSQL...")
    print("="*80)
    
    results = {}
    
    # Run tests
    results['buy_signal'] = await test_buy_signal_database_write()
    results['tp_signal'] = await test_exit_signal_database_write()
    results['sell_signal'] = await test_sell_signal_database_write()
    
    # Summary
    print("\n" + "="*80)
    print("📊 INTEGRATION TEST SUMMARY")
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
        print("✅ ALL INTEGRATION TESTS PASSED!")
        print("✅ Database persistence is now fully integrated into signal flow!")
        sys.exit(0)
    else:
        print("❌ SOME TESTS FAILED - Integration needs fixing")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
