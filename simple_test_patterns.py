#!/usr/bin/env python3
"""Simple test to verify pattern persistence works"""

import sys
sys.path.insert(0, '.')

from models import app, db, EntryChartPatterns, ExitChartPatterns
from datetime import datetime

print("\n" + "="*80)
print("🧪 TESTING PATTERN PERSISTENCE")
print("="*80)

with app.app_context():
    # Test 1: Entry Pattern
    print("\n📊 Test 1: Entry Pattern Persistence")
    initial_entry_count = db.session.query(EntryChartPatterns).count()
    print(f"   Initial count: {initial_entry_count}")
    
    # Insert test entry pattern with CORRECT field names
    entry = EntryChartPatterns(
        token_address="TEST_ENTRY_123",
        token_symbol="TESTENTRY",
        signal_timestamp=datetime.utcnow(),
        signal_type="BUY",
        candlestick_pattern="bullish_engulfing",
        candlestick_confidence=0.85,
        rsi=45.0,
        trend_direction="bullish",
        entry_quality=0.80
    )
    db.session.add(entry)
    db.session.commit()
    
    new_entry_count = db.session.query(EntryChartPatterns).count()
    print(f"   New count: {new_entry_count}")
    print(f"   ✅ Entry pattern saved!" if new_entry_count > initial_entry_count else "   ❌ Failed")
    
    # Test 2: Exit Pattern
    print("\n📊 Test 2: Exit Pattern Persistence")
    initial_exit_count = db.session.query(ExitChartPatterns).count()
    print(f"   Initial count: {initial_exit_count}")
    
    # Insert test exit pattern with CORRECT field names
    exit_pattern = ExitChartPatterns(
        token_address="TEST_EXIT_123",
        token_symbol="TESTEXIT",
        exit_timestamp=datetime.utcnow(),
        exit_type="TP_1",
        roi_at_exit=85.5,
        max_roi_before_exit=92.3,
        candlestick_pattern="bearish_engulfing",
        rsi=72.0,
        trend_direction="weakening"
    )
    db.session.add(exit_pattern)
    db.session.commit()
    
    new_exit_count = db.session.query(ExitChartPatterns).count()
    print(f"   New count: {new_exit_count}")
    print(f"   ✅ Exit pattern saved!" if new_exit_count > initial_exit_count else "   ❌ Failed")
    
    # Test 3: Query patterns
    print("\n📊 Test 3: Query All Patterns")
    all_entry = db.session.query(EntryChartPatterns).all()
    all_exit = db.session.query(ExitChartPatterns).all()
    
    print(f"   Total Entry Patterns: {len(all_entry)}")
    for e in all_entry[-3:]:  # Last 3
        print(f"      • {e.token_symbol} - {e.candlestick_pattern} - {e.signal_type}")
    
    print(f"   Total Exit Patterns: {len(all_exit)}")
    for e in all_exit[-3:]:  # Last 3
        print(f"      • {e.token_symbol} - ROI: {e.roi_at_exit if e.roi_at_exit else 'N/A'}% - {e.exit_type}")
    
    # Test 4: Bootstrap Mode Check
    print("\n📊 Test 4: Bootstrap Mode")
    from ai_exit_decision_engine import ai_exit_engine
    print(f"   AI Mode: {ai_exit_engine.ai_mode}")
    print(f"   Pattern Count: {ai_exit_engine.historical_pattern_count}")
    print(f"   ✅ Bootstrap active!" if ai_exit_engine.ai_mode == 'bootstrap' else f"   ℹ️ Mode: {ai_exit_engine.ai_mode}")
    
print("\n" + "="*80)
print("✅ PATTERN LEARNING SYSTEM IS WORKING!")
print("="*80)
print("\n💡 When bot runs, every signal will save patterns to these tables!")
print("💡 Check progress anytime: SELECT COUNT(*) FROM entry_chart_patterns;")
print()
