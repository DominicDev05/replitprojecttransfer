#!/usr/bin/env python3
"""
Test Golden Rules Implementation
Verifies 3-tier pattern matching and buy signal logic
"""

import sys
import json

# Test the 3-tier pattern matching logic
def test_golden_rules():
    print("=" * 70)
    print("TESTING GOLDEN RULES IMPLEMENTATION")
    print("=" * 70)
    
    # Import the AI system
    from buy_signal_ai_learning import buy_signal_ai
    
    # Test Token 1: Should match SUCCESSFUL patterns (BUY eligible)
    print("\n📊 TEST 1: Token matching SUCCESSFUL patterns")
    print("-" * 70)
    test_token_1 = {
        "entry_market_cap": 450000,  # Similar to BASE (437K)
        "entry_liquidity": 200000,
        "social_strength": 70,
        "chart_momentum": "bullish",
        "conviction_score": 10
    }
    
    result_1 = buy_signal_ai.calculate_three_tier_pattern_matching(test_token_1)
    print(f"Token 1 (similar to BASE - 1065% ROI winner):")
    print(f"  Recommendation: {result_1['recommendation']}")
    print(f"  Successful matches: {result_1['successful_matches']}")
    print(f"  Normal matches: {result_1['normal_matches']}")
    print(f"  Failure matches: {result_1['failure_matches']}")
    print(f"  Passes golden rules: {result_1['passes_golden_rules']}")
    
    # Test Token 2: Should match FAILURE patterns (LEARNING only)
    print("\n📊 TEST 2: Token matching FAILURE patterns")
    print("-" * 70)
    test_token_2 = {
        "entry_market_cap": 800000,  # High MC, common in failures
        "entry_liquidity": 50000,   # Low liquidity
        "social_strength": 30,      # Low social
        "chart_momentum": "bearish",
        "conviction_score": 5
    }
    
    result_2 = buy_signal_ai.calculate_three_tier_pattern_matching(test_token_2)
    print(f"Token 2 (failure-like pattern):")
    print(f"  Recommendation: {result_2['recommendation']}")
    print(f"  Successful matches: {result_2['successful_matches']}")
    print(f"  Normal matches: {result_2['normal_matches']}")
    print(f"  Failure matches: {result_2['failure_matches']}")
    print(f"  Passes golden rules: {result_2['passes_golden_rules']}")
    
    # Test Token 3: Has successful match but failures outweigh (LEARNING)
    print("\n📊 TEST 3: Successful match but failures outweigh")
    print("-" * 70)
    test_token_3 = {
        "entry_market_cap": 100000,  # Similar to Kaya (95% ROI)
        "entry_liquidity": 40000,
        "social_strength": 45,      # But poor social (common in failures)
        "chart_momentum": "neutral",
        "conviction_score": 6
    }
    
    result_3 = buy_signal_ai.calculate_three_tier_pattern_matching(test_token_3)
    print(f"Token 3 (mixed signals):")
    print(f"  Recommendation: {result_3['recommendation']}")
    print(f"  Successful matches: {result_3['successful_matches']}")
    print(f"  Normal matches: {result_3['normal_matches']}")
    print(f"  Failure matches: {result_3['failure_matches']}")
    print(f"  Passes golden rules: {result_3['passes_golden_rules']}")
    
    # Test the verify_signal_confidence integration
    print("\n" + "=" * 70)
    print("TESTING SIGNAL CONFIDENCE WITH GOLDEN RULES")
    print("=" * 70)
    
    from fixed_security_verification import verify_signal_confidence
    
    # Test high confidence token that matches successful patterns
    print("\n✅ TEST 4: 75% confidence + successful pattern match")
    print("-" * 70)
    token_data_good = {
        "name": "TestGoodToken",
        "entry_market_cap": 450000,
        "entry_liquidity": 200000,
        "social_strength": 70,
        "chart_momentum": "bullish",
        "conviction_score": 10
    }
    should_signal, reason = verify_signal_confidence(75.0, token_data_good)
    print(f"Should signal: {should_signal}")
    print(f"Signal category: {token_data_good.get('signal_category', 'None')}")
    print(f"Reason: {reason}")
    
    # Test high confidence token that FAILS golden rules
    print("\n🚫 TEST 5: 75% confidence but NO successful pattern match")
    print("-" * 70)
    token_data_bad = {
        "name": "TestBadToken",
        "entry_market_cap": 800000,
        "entry_liquidity": 50000,
        "social_strength": 30,
        "chart_momentum": "bearish",
        "conviction_score": 5
    }
    should_signal, reason = verify_signal_confidence(75.0, token_data_bad)
    print(f"Should signal: {should_signal}")
    print(f"Signal category: {token_data_bad.get('signal_category', 'None')}")
    print(f"Reason: {reason}")
    
    # Test medium confidence (50-65%)
    print("\n🧪 TEST 6: 55% confidence (should be LEARNING)")
    print("-" * 70)
    token_data_medium = {
        "name": "TestMediumToken",
        "entry_market_cap": 300000,
        "entry_liquidity": 100000,
        "social_strength": 50,
        "chart_momentum": "neutral",
        "conviction_score": 7
    }
    should_signal, reason = verify_signal_confidence(55.0, token_data_medium)
    print(f"Should signal: {should_signal}")
    print(f"Signal category: {token_data_medium.get('signal_category', 'None')}")
    print(f"Reason: {reason}")
    
    print("\n" + "=" * 70)
    print("GOLDEN RULES TEST COMPLETE")
    print("=" * 70)
    
    # Verify data files exist
    import os
    print("\n📁 Verifying 3-tier data files:")
    files = [
        "ai_learning/failures.json",
        "ai_learning/normal_outcomes.json", 
        "ai_learning/successful_outcomes.json"
    ]
    for file in files:
        if os.path.exists(file):
            with open(file, 'r') as f:
                data = json.load(f)
                print(f"  ✅ {file}: {len(data)} tokens")
        else:
            print(f"  ❌ {file}: NOT FOUND")

if __name__ == "__main__":
    test_golden_rules()
