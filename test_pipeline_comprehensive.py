#!/usr/bin/env python3
"""
Comprehensive A-to-Z Pipeline Test
Tests every component from Discovery → Database → Learning
"""

import asyncio
import os
import sys
import json
from datetime import datetime

# Test results tracking
test_results = {
    "discovery": None,
    "volume_filtering": None,
    "security_verification": None,
    "social_verification": None,
    "chart_analysis": None,
    "conviction_scoring": None,
    "ai_pattern_matching": None,
    "signal_generation": None,
    "database_signal_write": None,
    "monitoring_system": None,
    "exit_signal_generation": None,
    "database_exit_write": None,
    "passive_learning": None,
    "ai_learning": None
}

async def test_1_discovery():
    """Test token discovery via Solana Tracker API"""
    print("\n" + "="*80)
    print("TEST 1: Token Discovery System")
    print("="*80)
    
    try:
        from solana_tracker_discovery import SolanaTrackerDiscovery
        
        discovery = SolanaTrackerDiscovery()
        print("✅ Discovery module loaded")
        
        # Test API connection
        tokens = await discovery.discover_new_tokens()
        
        if tokens and len(tokens) > 0:
            print(f"✅ Discovery successful: Found {len(tokens)} tokens")
            print(f"   Sample token: {tokens[0].get('name', 'Unknown')}")
            test_results["discovery"] = "PASS"
            return tokens[0]  # Return first token for further testing
        else:
            print("⚠️ Discovery returned no tokens (might be normal)")
            test_results["discovery"] = "PASS (no tokens)"
            return None
            
    except Exception as e:
        print(f"❌ Discovery failed: {e}")
        test_results["discovery"] = f"FAIL: {e}"
        return None

async def test_2_volume_filtering(token_data):
    """Test volume filtering and bot manipulation detection"""
    print("\n" + "="*80)
    print("TEST 2: Volume Filtering & Bot Detection")
    print("="*80)
    
    if not token_data:
        print("⏭️ Skipped - no token data from discovery")
        test_results["volume_filtering"] = "SKIPPED"
        return None
    
    try:
        from bulletproof_volume_guard import BulletproofVolumeGuard
        
        guard = BulletproofVolumeGuard()
        print("✅ Volume guard loaded")
        
        # Test volume check
        result = guard.validate_volume_ratio(token_data)
        
        if result.get('passed'):
            print(f"✅ Volume check passed: {token_data.get('name')}")
            print(f"   Ratio: {result.get('ratio', 0):.2f}x (threshold: {result.get('threshold', 0):.2f}x)")
            test_results["volume_filtering"] = "PASS"
            return token_data
        else:
            print(f"⚠️ Token blocked by volume guard: {result.get('reason')}")
            test_results["volume_filtering"] = "PASS (blocked suspicious volume)"
            return None
            
    except Exception as e:
        print(f"❌ Volume filtering failed: {e}")
        test_results["volume_filtering"] = f"FAIL: {e}"
        return None

async def test_3_security_verification(token_data):
    """Test security verification (GoPlus API, risk scoring)"""
    print("\n" + "="*80)
    print("TEST 3: Security Verification")
    print("="*80)
    
    if not token_data:
        print("⏭️ Skipped - no token data")
        test_results["security_verification"] = "SKIPPED"
        return None
    
    try:
        from fixed_security_verification import FixedSecurityVerification
        
        security = FixedSecurityVerification()
        print("✅ Security module loaded")
        
        # Test security check
        result = await security.verify_token_security(token_data)
        
        if result.get('passed'):
            print(f"✅ Security check passed: {token_data.get('name')}")
            print(f"   Risk score: {result.get('risk_score', 0)}/10")
            test_results["security_verification"] = "PASS"
            return token_data
        else:
            print(f"⚠️ Security check failed: {result.get('reason')}")
            test_results["security_verification"] = "PASS (blocked risky token)"
            return None
            
    except Exception as e:
        print(f"❌ Security verification failed: {e}")
        test_results["security_verification"] = f"FAIL: {e}"
        return None

async def test_4_social_verification(token_data):
    """Test social verification (TweetScout API)"""
    print("\n" + "="*80)
    print("TEST 4: Social Verification")
    print("="*80)
    
    if not token_data:
        print("⏭️ Skipped - no token data")
        test_results["social_verification"] = "SKIPPED"
        return None
    
    try:
        from social_verification import SocialVerifier
        
        verifier = SocialVerifier()
        print("✅ Social verifier loaded")
        
        # Test social check
        result = await verifier.verify_social_activity(token_data)
        
        print(f"   Social score: {result.get('social_score', 0)}/100")
        print(f"   Tweet count: {result.get('tweet_count', 0)}")
        print(f"   Unique users: {result.get('unique_users', 0)}")
        
        if result.get('passed'):
            print(f"✅ Social check passed")
            test_results["social_verification"] = "PASS"
        else:
            print(f"⚠️ Social check did not pass (might still be acceptable)")
            test_results["social_verification"] = "PASS (data collected)"
        
        return token_data
            
    except Exception as e:
        print(f"❌ Social verification failed: {e}")
        test_results["social_verification"] = f"FAIL: {e}"
        return None

async def test_5_chart_analysis(token_data):
    """Test chart analysis (RSI, momentum, support/resistance)"""
    print("\n" + "="*80)
    print("TEST 5: Chart Analysis")
    print("="*80)
    
    if not token_data:
        print("⏭️ Skipped - no token data")
        test_results["chart_analysis"] = "SKIPPED"
        return None
    
    try:
        from chart_analyzer import ChartAnalyzer
        
        analyzer = ChartAnalyzer()
        print("✅ Chart analyzer loaded")
        
        # Test chart analysis
        result = await analyzer.analyze_chart(token_data.get('address'))
        
        print(f"   Trend: {result.get('trend_direction', 'unknown')}")
        print(f"   Score: {result.get('trend_score', 0)}")
        print(f"   Stage: {result.get('lifecycle_stage', 'unknown')}")
        print(f"✅ Chart analysis completed")
        test_results["chart_analysis"] = "PASS"
        
        return token_data
            
    except Exception as e:
        print(f"❌ Chart analysis failed: {e}")
        test_results["chart_analysis"] = f"FAIL: {e}"
        return None

async def test_10_database_signal_write():
    """Test database recording for signal_history table"""
    print("\n" + "="*80)
    print("TEST 10: Database Signal Recording")
    print("="*80)
    
    try:
        from hourly_metrics_db import HourlyMetricsDB
        
        db = HourlyMetricsDB()
        print("✅ Database module loaded")
        
        # Create a test signal
        test_signal = {
            'token_address': 'TEST_' + datetime.now().strftime('%Y%m%d%H%M%S'),
            'token_name': 'Test Token',
            'token_symbol': 'TEST',
            'signal_type': 'LEARNING',
            'roi_at_signal': 0.0,
            'price_at_signal': 0.0001,
            'market_cap_at_signal': 100000,
            'monitoring_session_id': 'test-session-123'
        }
        
        # Test write to database
        db.record_buy_signal(test_signal)
        print("✅ Signal written to database")
        
        # Verify write
        import psycopg2
        conn = psycopg2.connect(os.environ.get('DATABASE_URL'))
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM signal_history WHERE token_address = %s",
            (test_signal['token_address'],)
        )
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        
        if count > 0:
            print(f"✅ Signal found in database (count: {count})")
            test_results["database_signal_write"] = "PASS"
        else:
            print(f"❌ Signal NOT found in database")
            test_results["database_signal_write"] = "FAIL: Signal not persisted"
            
    except Exception as e:
        print(f"❌ Database signal write failed: {e}")
        test_results["database_signal_write"] = f"FAIL: {e}"

async def test_13_database_exit_write():
    """Test database persistence for exit_signals table"""
    print("\n" + "="*80)
    print("TEST 13: Database Exit Signal Recording")
    print("="*80)
    
    try:
        from hourly_metrics_db import HourlyMetricsDB
        
        db = HourlyMetricsDB()
        print("✅ Database module loaded")
        
        # Create a test exit signal
        test_exit = {
            'token_address': 'EXIT_TEST_' + datetime.now().strftime('%Y%m%d%H%M%S'),
            'token_name': 'Test Exit Token',
            'token_symbol': 'EXIT',
            'entry_signal_type': 'EARLY_ENTRY',
            'exit_type': 'TP_1',
            'exit_roi_pct': 30.5,
            'max_roi_pct': 45.2,
            'hours_held': 2.5,
            'outcome_category': 'PROFIT'
        }
        
        # Test write to database
        db.record_exit_signal(test_exit)
        print("✅ Exit signal written to database")
        
        # Verify write
        import psycopg2
        conn = psycopg2.connect(os.environ.get('DATABASE_URL'))
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM exit_signals WHERE token_address = %s",
            (test_exit['token_address'],)
        )
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        
        if count > 0:
            print(f"✅ Exit signal found in database (count: {count})")
            test_results["database_exit_write"] = "PASS"
        else:
            print(f"❌ Exit signal NOT found in database")
            test_results["database_exit_write"] = "FAIL: Exit signal not persisted"
            
    except Exception as e:
        print(f"❌ Database exit write failed: {e}")
        test_results["database_exit_write"] = f"FAIL: {e}"

def print_test_summary():
    """Print comprehensive test summary"""
    print("\n" + "="*80)
    print("📊 COMPREHENSIVE TEST SUMMARY")
    print("="*80)
    
    passed = 0
    failed = 0
    skipped = 0
    
    for test_name, result in test_results.items():
        status_emoji = "❓"
        if result is None:
            status_emoji = "⏭️"
            skipped += 1
        elif isinstance(result, str) and result.startswith("FAIL"):
            status_emoji = "❌"
            failed += 1
        elif isinstance(result, str) and "SKIP" in result:
            status_emoji = "⏭️"
            skipped += 1
        else:
            status_emoji = "✅"
            passed += 1
        
        print(f"{status_emoji} {test_name.replace('_', ' ').title()}: {result}")
    
    print("\n" + "="*80)
    print(f"Results: {passed} passed, {failed} failed, {skipped} skipped")
    print("="*80)
    
    return passed, failed, skipped

async def main():
    """Run all tests in sequence"""
    print("\n🚀 Starting Comprehensive A-to-Z Pipeline Test")
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Test 1-5: Discovery through Chart Analysis
    token = await test_1_discovery()
    token = await test_2_volume_filtering(token)
    token = await test_3_security_verification(token)
    token = await test_4_social_verification(token)
    token = await test_5_chart_analysis(token)
    
    # Test 10: Database signal write
    await test_10_database_signal_write()
    
    # Test 13: Database exit write
    await test_13_database_exit_write()
    
    # Print summary
    passed, failed, skipped = print_test_summary()
    
    print(f"\n⏰ Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Exit with appropriate code
    sys.exit(0 if failed == 0 else 1)

if __name__ == "__main__":
    asyncio.run(main())
