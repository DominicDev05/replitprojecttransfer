#!/usr/bin/env python3
"""
Test AI Confidence System

This script tests the new AI confidence analyzer to ensure it:
1. Loads historical data properly
2. Finds similar tokens
3. Calculates different confidence scores for different token types
4. Provides meaningful reasoning
5. Learns from winners vs losers
"""

import json
import logging
from ai_confidence_analyzer import ai_confidence_analyzer, analyze_token_with_ai

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_test")

def test_ai_confidence_system():
    """Test the AI confidence system with different token scenarios"""
    
    print("🤖 TESTING AI CONFIDENCE SYSTEM")
    print("=" * 50)
    
    # Test 1: High-confidence token (similar to historical winners)
    print("\n📈 TEST 1: High-confidence scenario (similar to historical winners)")
    winner_like_token = {
        'name': 'Test Winner Token',
        'symbol': 'WINNER',
        'address': 'test_winner_address',
        'market_cap': 200000,  # Sweet spot
        'liquidity': 50000,     # Good liquidity ratio
        'social_score': 85,     # High social score
        'conviction_score': 10, # High conviction
        'volume_5min': 25000,   # Good volume
        'age_hours': 12         # Established but not too old
    }
    
    result1 = analyze_token_with_ai(winner_like_token.copy())
    print(f"   Confidence: {result1.get('confidence_percentage', 0):.1f}%")
    print(f"   ML Used: {result1.get('ml_confidence_used', False)}")
    print(f"   10x Prob: {result1.get('ten_x_probability', 0):.1%}")
    print(f"   Historical Sample: {result1.get('historical_sample_size', 0)} tokens")
    print(f"   AI Level: {result1.get('ai_confidence_level', 'unknown')}")
    print(f"   Reasoning: {result1.get('ai_reasoning', 'No reasoning')[:100]}...")
    
    # Test 2: Low-confidence token (similar to historical losers)
    print("\n📉 TEST 2: Low-confidence scenario (risky characteristics)")
    loser_like_token = {
        'name': 'Test Risky Token',
        'symbol': 'RISKY',
        'address': 'test_risky_address',
        'market_cap': 3000000,  # Too high
        'liquidity': 10000,     # Low liquidity
        'social_score': 25,     # Low social score
        'conviction_score': 3,  # Low conviction
        'volume_5min': 0,       # No volume
        'age_hours': 0.5        # Too new
    }
    
    result2 = analyze_token_with_ai(loser_like_token.copy())
    print(f"   Confidence: {result2.get('confidence_percentage', 0):.1f}%")
    print(f"   ML Used: {result2.get('ml_confidence_used', False)}")
    print(f"   10x Prob: {result2.get('ten_x_probability', 0):.1%}")
    print(f"   Historical Sample: {result2.get('historical_sample_size', 0)} tokens")
    print(f"   AI Level: {result2.get('ai_confidence_level', 'unknown')}")
    print(f"   Reasoning: {result2.get('ai_reasoning', 'No reasoning')[:100]}...")
    
    # Test 3: Medium confidence token
    print("\n📊 TEST 3: Medium-confidence scenario (mixed signals)")
    medium_token = {
        'name': 'Test Medium Token',
        'symbol': 'MEDIUM',
        'address': 'test_medium_address',
        'market_cap': 400000,   # Moderate
        'liquidity': 80000,     # Good liquidity
        'social_score': 60,     # Medium social
        'conviction_score': 7,  # Medium conviction
        'volume_5min': 15000,   # Moderate volume
        'age_hours': 24         # Established
    }
    
    result3 = analyze_token_with_ai(medium_token.copy())
    print(f"   Confidence: {result3.get('confidence_percentage', 0):.1f}%")
    print(f"   ML Used: {result3.get('ml_confidence_used', False)}")
    print(f"   10x Prob: {result3.get('ten_x_probability', 0):.1%}")
    print(f"   Historical Sample: {result3.get('historical_sample_size', 0)} tokens")
    print(f"   AI Level: {result3.get('ai_confidence_level', 'unknown')}")
    print(f"   Reasoning: {result3.get('ai_reasoning', 'No reasoning')[:100]}...")
    
    # Test 4: Check if AI differentiates between tokens
    print("\n🧠 ANALYSIS SUMMARY:")
    print("-" * 30)
    conf1 = result1.get('confidence_percentage', 0)
    conf2 = result2.get('confidence_percentage', 0)
    conf3 = result3.get('confidence_percentage', 0)
    
    print(f"Winner-like confidence: {conf1:.1f}%")
    print(f"Risky token confidence: {conf2:.1f}%")
    print(f"Medium token confidence: {conf3:.1f}%")
    
    # Check if AI is actually differentiating
    if conf1 > conf3 > conf2:
        print("✅ SUCCESS: AI correctly differentiates between token types!")
        print(f"   Range: {conf1:.1f}% (high) → {conf3:.1f}% (medium) → {conf2:.1f}% (low)")
    elif conf1 == conf2 == conf3:
        print("❌ FAILURE: AI gives identical scores - not learning from data")
    else:
        print("⚠️ PARTIAL: AI shows some differentiation but may need improvement")
    
    # Test 5: Check historical data loading
    print(f"\n📚 HISTORICAL DATA CHECK:")
    print(f"   Historical signals loaded: {len(ai_confidence_analyzer.historical_data)}")
    print(f"   Pattern weights learned: {len(ai_confidence_analyzer.pattern_weights)}")
    
    if len(ai_confidence_analyzer.historical_data) > 0:
        print("✅ Historical data loaded successfully")
        
        # Check if we have winner/loser data
        winners = [s for s in ai_confidence_analyzer.historical_data if s.get('was_profitable', s.get('final_roi', 0) > 0)]
        losers = [s for s in ai_confidence_analyzer.historical_data if not s.get('was_profitable', s.get('final_roi', 0) <= 0)]
        
        print(f"   Winners found: {len(winners)}")
        print(f"   Losers found: {len(losers)}")
        
        if len(winners) > 0 and len(losers) > 0:
            print("✅ AI has both winner and loser data for learning")
        else:
            print("⚠️ Limited winner/loser data - AI learning may be constrained")
            
    else:
        print("❌ No historical data loaded - AI learning disabled")
    
    print("\n🎯 INTEGRATION TEST RESULTS:")
    print("-" * 40)
    
    # Check if all required fields are present
    required_fields = ['confidence_percentage', 'ml_confidence_used', 'ai_reasoning', 
                      'ten_x_probability', 'ai_confidence_level']
    
    missing_fields = []
    for field in required_fields:
        if field not in result1:
            missing_fields.append(field)
    
    if not missing_fields:
        print("✅ All required AI confidence fields present")
    else:
        print(f"❌ Missing required fields: {missing_fields}")
    
    # Check if AI reasoning is meaningful
    reasoning1 = result1.get('ai_reasoning', '')
    if len(reasoning1) > 20 and 'similar tokens' in reasoning1.lower():
        print("✅ AI reasoning appears meaningful and detailed")
    else:
        print("❌ AI reasoning appears generic or missing")
    
    # Check if ml_confidence_used is True
    ml_used = result1.get('ml_confidence_used', False)
    if ml_used:
        print("✅ ML confidence flag correctly set to True")
    else:
        print("❌ ML confidence flag not set - integration issue")
    
    print("\n" + "=" * 50)
    print("🤖 AI CONFIDENCE SYSTEM TEST COMPLETE")
    
    return {
        'winner_confidence': conf1,
        'risky_confidence': conf2,
        'medium_confidence': conf3,
        'historical_data_count': len(ai_confidence_analyzer.historical_data),
        'differentiation_working': conf1 > conf3 > conf2,
        'ml_integration_working': ml_used
    }

def test_conviction_scoring_integration():
    """Test integration with conviction scoring system"""
    print("\n🔧 TESTING CONVICTION SCORING INTEGRATION")
    print("=" * 50)
    
    try:
        from V2_conviction_scoring_complete import calculate_additive_conviction
        
        # Test token for conviction scoring
        test_token = {
            'name': 'Integration Test Token',
            'symbol': 'INTEGRATE',
            'address': 'test_integration_address',
            'market_cap': 300000,
            'liquidity': 60000,
            'social_score': 75,
            'tweet_count': 20,
            'unique_users': 15,
            'avg_engagement': 500,
            'volume_5min': 35000,
            'volume_30min_avg': 15000,
            'price_slope': 0.02,
            'trend_direction': 'bullish',
            'trend_score': 2,
            'lifecycle_stage': 'growth',
            'age_hours': 8
        }
        
        print("🎯 Testing conviction scoring with AI integration...")
        
        # This should trigger the AI confidence analysis
        conviction_score = calculate_additive_conviction(test_token)
        
        print(f"📊 Results:")
        print(f"   Conviction Score: {conviction_score}")
        print(f"   AI Confidence: {test_token.get('confidence_percentage', 'NOT SET')}")
        print(f"   ML Used: {test_token.get('ml_confidence_used', 'NOT SET')}")
        print(f"   AI Reasoning: {test_token.get('ai_reasoning', 'NOT SET')[:100]}...")
        
        # Check if AI fields were added
        ai_fields_added = all(field in test_token for field in 
                             ['confidence_percentage', 'ml_confidence_used', 'ai_reasoning'])
        
        if ai_fields_added:
            print("✅ AI confidence integration with conviction scoring works!")
        else:
            print("❌ AI confidence integration failed - fields not added to token_data")
        
        return ai_fields_added
        
    except Exception as e:
        print(f"❌ Conviction scoring integration test failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 STARTING COMPREHENSIVE AI CONFIDENCE SYSTEM TEST")
    print("=" * 60)
    
    # Test 1: AI confidence system
    test_results = test_ai_confidence_system()
    
    # Test 2: Integration with conviction scoring
    integration_works = test_conviction_scoring_integration()
    
    # Final summary
    print("\n🏁 FINAL TEST SUMMARY")
    print("=" * 30)
    
    tests_passed = 0
    total_tests = 6
    
    if test_results['differentiation_working']:
        print("✅ AI differentiation between token types: PASS")
        tests_passed += 1
    else:
        print("❌ AI differentiation between token types: FAIL")
    
    if test_results['ml_integration_working']:
        print("✅ ML confidence flag integration: PASS")
        tests_passed += 1
    else:
        print("❌ ML confidence flag integration: FAIL")
    
    if test_results['historical_data_count'] > 0:
        print("✅ Historical data loading: PASS")
        tests_passed += 1
    else:
        print("❌ Historical data loading: FAIL")
    
    if integration_works:
        print("✅ Conviction scoring integration: PASS")
        tests_passed += 1
    else:
        print("❌ Conviction scoring integration: FAIL")
    
    if test_results['winner_confidence'] > 60:
        print("✅ Winner-like token confidence appropriate: PASS")
        tests_passed += 1
    else:
        print("❌ Winner-like token confidence too low: FAIL")
    
    if test_results['risky_confidence'] < 50:
        print("✅ Risky token confidence appropriately low: PASS")
        tests_passed += 1
    else:
        print("❌ Risky token confidence too high: FAIL")
    
    print(f"\n📊 OVERALL SCORE: {tests_passed}/{total_tests} tests passed")
    
    if tests_passed >= 5:
        print("🎉 AI CONFIDENCE SYSTEM: WORKING WELL!")
    elif tests_passed >= 3:
        print("⚠️ AI CONFIDENCE SYSTEM: PARTIALLY WORKING - needs improvement")
    else:
        print("🚨 AI CONFIDENCE SYSTEM: MAJOR ISSUES - requires fixes")