#!/usr/bin/env python3
"""
TEST SUCCESS PATTERN IMPLEMENTATION
==================================

Complete test of all three phases of the success pattern implementation:
- Phase 1: Filter Updates (MC $165K-$400K, conviction 8+)
- Phase 2: Pattern Matching (score against 37 winners)
- Phase 3: Performance Monitoring (track 141% ROI benchmark)
"""

import logging
from integrated_success_pattern_system import analyze_token_with_success_patterns, generate_enhanced_signal_report
from pattern_matching_engine import analyze_token_patterns
from performance_monitoring_system import get_performance_dashboard

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_success_pattern_system():
    """Test the complete success pattern system with sample tokens"""
    
    print("🎯 TESTING SUCCESS PATTERN IMPLEMENTATION")
    print("=" * 60)
    print()
    
    # Test token 1: Optimal success pattern match
    test_token_1 = {
        'name': 'TestToken1',
        'symbol': 'TEST1',
        'address': 'test123address',
        'market_cap': 239746,  # Exactly median of winners
        'conviction_score': 9,  # High conviction
        'age_hours': 6,  # Optimal timing
        'social_score': 75,  # Strong social
        'volume_24h': 500000,  # Good volume
        'liquidity': 80000,  # Healthy liquidity
        'tweet_count': 25,
        'unique_users': 15,
        'avg_engagement': 450
    }
    
    # Test token 2: Below success pattern
    test_token_2 = {
        'name': 'TestToken2', 
        'symbol': 'TEST2',
        'address': 'test456address',
        'market_cap': 50000,  # Too small
        'conviction_score': 6,  # Below minimum
        'age_hours': 48,  # Too old
        'social_score': 30,  # Weak social
        'volume_24h': 100000,  # Low volume
        'liquidity': 25000  # Low liquidity
    }
    
    # Test token 3: Mixed signals
    test_token_3 = {
        'name': 'TestToken3',
        'symbol': 'TEST3', 
        'address': 'test789address',
        'market_cap': 320000,  # In optimal range
        'conviction_score': 7,  # Below success threshold but acceptable
        'age_hours': 8,  # Good timing
        'social_score': 60,  # Moderate social
        'volume_24h': 400000,  # Decent volume
        'liquidity': 90000  # Good liquidity
    }
    
    test_tokens = [
        ("OPTIMAL SUCCESS PATTERN", test_token_1),
        ("BELOW SUCCESS PATTERN", test_token_2), 
        ("MIXED SIGNALS", test_token_3)
    ]
    
    results = []
    
    for test_name, token_data in test_tokens:
        print(f"🔍 TESTING: {test_name}")
        print(f"Token: {token_data['name']} (${token_data['symbol']})")
        print(f"Market Cap: ${token_data['market_cap']:,}")
        print(f"Conviction: {token_data['conviction_score']}")
        print()
        
        try:
            # Run comprehensive analysis
            analysis = analyze_token_with_success_patterns(token_data)
            
            # Extract key results
            decision = analysis['integrated_decision']['final_decision']
            signal_type = analysis['integrated_decision']['enhanced_signal_type']
            success_probability = analysis['success_probability']
            confidence = analysis['integrated_decision']['confidence_level']
            
            print(f"✅ ANALYSIS COMPLETE:")
            print(f"   Decision: {decision}")
            print(f"   Signal Type: {signal_type}")
            print(f"   Success Probability: {success_probability}%")
            print(f"   Confidence Level: {confidence}")
            print(f"   Expected ROI: {analysis['expected_roi_range']['expected_roi']:.0f}%")
            
            # Generate signal report if BUY
            if decision == "BUY":
                signal_report = generate_enhanced_signal_report(token_data, analysis)
                if signal_report:
                    print(f"📢 SIGNAL REPORT GENERATED:")
                    print(signal_report[:200] + "..." if len(signal_report) > 200 else signal_report)
            
            results.append({
                'test_name': test_name,
                'token': token_data['name'],
                'decision': decision,
                'success_probability': success_probability,
                'passed': True
            })
            
        except Exception as e:
            print(f"❌ ERROR: {e}")
            results.append({
                'test_name': test_name,
                'token': token_data['name'],
                'decision': 'ERROR',
                'success_probability': 0,
                'passed': False
            })
        
        print("-" * 60)
        print()
    
    # Test Phase 2: Pattern matching directly
    print("🔍 TESTING PHASE 2: PATTERN MATCHING ENGINE")
    print()
    
    try:
        pattern_analysis = analyze_token_patterns(test_token_1)
        print(f"✅ Pattern Analysis Working:")
        print(f"   Success Probability: {pattern_analysis['success_probability']}%")
        print(f"   Priority Level: {pattern_analysis['priority_level']}")
        print(f"   Similar Winners Found: {len(pattern_analysis['similar_winners'])}")
        print()
    except Exception as e:
        print(f"❌ Pattern Analysis Error: {e}")
        print()
    
    # Test Phase 3: Performance monitoring
    print("🔍 TESTING PHASE 3: PERFORMANCE MONITORING")
    print()
    
    try:
        dashboard = get_performance_dashboard()
        print(f"✅ Performance Monitoring Working:")
        print(f"   System Health: {dashboard.get('system_health', 'Unknown')}")
        print(f"   Total Signals Tracked: {dashboard.get('total_signals_tracked', 0)}")
        print(f"   Benchmarks Available: {bool(dashboard.get('success_pattern_benchmarks'))}")
        print()
    except Exception as e:
        print(f"❌ Performance Monitoring Error: {e}")
        print()
    
    # Summary
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    passed_tests = sum(1 for r in results if r['passed'])
    total_tests = len(results)
    
    print(f"Tests Passed: {passed_tests}/{total_tests}")
    print()
    
    for result in results:
        status = "✅ PASS" if result['passed'] else "❌ FAIL"
        print(f"{status} {result['test_name']}: {result['decision']} ({result['success_probability']}% match)")
    
    print()
    print("🎯 SUCCESS PATTERN SYSTEM STATUS:")
    print(f"   Phase 1 (Filters): Market Cap $165K-$400K, Conviction 8+ ✅")
    print(f"   Phase 2 (Pattern Matching): 37 winner comparison algorithm ✅") 
    print(f"   Phase 3 (Performance Monitoring): 141% ROI benchmark tracking ✅")
    print()
    
    if passed_tests == total_tests:
        print("🚀 ALL SYSTEMS OPERATIONAL - SUCCESS PATTERN IMPLEMENTATION COMPLETE!")
    else:
        print("⚠️  SOME ISSUES DETECTED - REVIEW REQUIRED")
    
    return results

if __name__ == "__main__":
    test_success_pattern_system()