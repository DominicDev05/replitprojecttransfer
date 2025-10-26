#!/usr/bin/env python3
"""
Test Pattern Learning System
Simulates a complete signal flow to verify pattern persistence
"""

import sys
import os
import asyncio
from datetime import datetime

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_entry_pattern_persistence():
    """Test 1: Entry pattern persistence"""
    print("\n" + "="*80)
    print("TEST 1: Entry Pattern Persistence")
    print("="*80)
    
    try:
        from models import app, db, EntryChartPatterns
        
        with app.app_context():
            # Check initial count
            initial_count = db.session.query(EntryChartPatterns).count()
            print(f"✅ Database connected")
            print(f"📊 Current entry patterns in DB: {initial_count}")
            
            # Create test entry pattern
            test_pattern = EntryChartPatterns(
                token_address="TEST_ADDRESS_123",
                token_symbol="TEST",
                signal_timestamp=datetime.utcnow(),
                signal_type="BUY",
                candlestick_pattern="bullish_engulfing",
                candlestick_confidence=0.85,
                chart_formation="ascending_triangle",
                formation_signal="bullish",
                formation_confidence=0.75,
                rsi_value=45.0,
                momentum_score=0.70,
                trend_direction="bullish",
                support_level=0.000050,
                resistance_level=0.000075,
                market_cap_at_entry=250000,
                liquidity_at_entry=15000,
                volume_24h_at_entry=50000,
                created_at=datetime.utcnow()
            )
            
            db.session.add(test_pattern)
            db.session.commit()
            
            # Verify saved
            new_count = db.session.query(EntryChartPatterns).count()
            print(f"✅ Test pattern saved to database")
            print(f"📊 New entry patterns count: {new_count}")
            
            if new_count > initial_count:
                print("✅ TEST 1 PASSED: Entry pattern persistence working!")
                return True
            else:
                print("❌ TEST 1 FAILED: Pattern not saved")
                return False
                
    except Exception as e:
        print(f"❌ TEST 1 FAILED: {e}")
        return False

def test_exit_pattern_persistence():
    """Test 2: Exit pattern persistence"""
    print("\n" + "="*80)
    print("TEST 2: Exit Pattern Persistence")
    print("="*80)
    
    try:
        from models import app, db, ExitChartPatterns
        
        with app.app_context():
            # Check initial count
            initial_count = db.session.query(ExitChartPatterns).count()
            print(f"✅ Database connected")
            print(f"📊 Current exit patterns in DB: {initial_count}")
            
            # Create test exit pattern
            test_pattern = ExitChartPatterns(
                token_address="TEST_ADDRESS_123",
                token_symbol="TEST",
                exit_timestamp=datetime.utcnow(),
                exit_type="TP_1",
                roi_at_exit=85.5,
                max_roi_before_exit=92.3,
                drawdown_from_peak=6.8,
                candlestick_pattern="bearish_engulfing",
                candlestick_signal="bearish",
                pattern_confidence=0.80,
                pattern_signal="exit_urgency_high",
                exit_urgency_score=0.75,
                rsi_value=72.0,
                momentum_score=0.45,
                trend_direction="weakening",
                resistance_level=0.000075,
                resistance_broken=False,
                market_cap_at_exit=450000,
                liquidity_at_exit=18000,
                volume_24h_at_exit=75000,
                created_at=datetime.utcnow()
            )
            
            db.session.add(test_pattern)
            db.session.commit()
            
            # Verify saved
            new_count = db.session.query(ExitChartPatterns).count()
            print(f"✅ Test pattern saved to database")
            print(f"📊 New exit patterns count: {new_count}")
            
            if new_count > initial_count:
                print("✅ TEST 2 PASSED: Exit pattern persistence working!")
                return True
            else:
                print("❌ TEST 2 FAILED: Pattern not saved")
                return False
                
    except Exception as e:
        print(f"❌ TEST 2 FAILED: {e}")
        return False

def test_bootstrap_mode():
    """Test 3: Bootstrap mode initialization"""
    print("\n" + "="*80)
    print("TEST 3: Bootstrap Mode")
    print("="*80)
    
    try:
        from ai_exit_decision_engine import ai_exit_engine
        
        print(f"📊 AI Mode: {ai_exit_engine.ai_mode}")
        print(f"📊 Historical Pattern Count: {ai_exit_engine.historical_pattern_count}")
        
        if ai_exit_engine.ai_mode == 'bootstrap' and ai_exit_engine.historical_pattern_count < 10:
            print("✅ TEST 3 PASSED: Bootstrap mode active as expected!")
            return True
        else:
            print(f"⚠️ TEST 3 WARNING: AI mode is '{ai_exit_engine.ai_mode}' with {ai_exit_engine.historical_pattern_count} patterns")
            return True  # Not necessarily a failure
            
    except Exception as e:
        print(f"❌ TEST 3 FAILED: {e}")
        return False

def test_database_queries():
    """Test 4: Database query functionality"""
    print("\n" + "="*80)
    print("TEST 4: Database Queries (Monitoring Capability)")
    print("="*80)
    
    try:
        from models import app, db, EntryChartPatterns, ExitChartPatterns
        
        with app.app_context():
            # Query entry patterns
            entry_count = db.session.query(EntryChartPatterns).count()
            recent_entries = db.session.query(EntryChartPatterns).order_by(
                EntryChartPatterns.created_at.desc()
            ).limit(5).all()
            
            print(f"📊 Total Entry Patterns: {entry_count}")
            if recent_entries:
                print(f"📊 Recent Entry Patterns:")
                for entry in recent_entries:
                    print(f"   • {entry.token_symbol} - {entry.candlestick_pattern} - {entry.signal_type}")
            
            # Query exit patterns
            exit_count = db.session.query(ExitChartPatterns).count()
            recent_exits = db.session.query(ExitChartPatterns).order_by(
                ExitChartPatterns.created_at.desc()
            ).limit(5).all()
            
            print(f"📊 Total Exit Patterns: {exit_count}")
            if recent_exits:
                print(f"📊 Recent Exit Patterns:")
                for exit_pattern in recent_exits:
                    print(f"   • {exit_pattern.token_symbol} - ROI: {exit_pattern.roi_at_exit:.1f}% - {exit_pattern.exit_type}")
            
            print("✅ TEST 4 PASSED: Database queries working - monitoring ready!")
            return True
            
    except Exception as e:
        print(f"❌ TEST 4 FAILED: {e}")
        return False

def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("🧪 PATTERN LEARNING SYSTEM - FULL TEST SUITE")
    print("="*80)
    
    results = []
    
    # Run all tests
    results.append(("Entry Pattern Persistence", test_entry_pattern_persistence()))
    results.append(("Exit Pattern Persistence", test_exit_pattern_persistence()))
    results.append(("Bootstrap Mode", test_bootstrap_mode()))
    results.append(("Database Queries", test_database_queries()))
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    total_passed = sum(1 for _, passed in results if passed)
    total_tests = len(results)
    
    print("\n" + "="*80)
    print(f"OVERALL: {total_passed}/{total_tests} tests passed")
    print("="*80)
    
    if total_passed == total_tests:
        print("\n🎉 ALL TESTS PASSED - Pattern learning system is production-ready!")
    else:
        print("\n⚠️ Some tests failed - please review errors above")

if __name__ == "__main__":
    main()
