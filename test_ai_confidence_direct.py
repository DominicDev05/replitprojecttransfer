#!/usr/bin/env python3
"""
Direct test of AI confidence analyzer to verify it's working properly
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_confidence_analyzer import analyze_token_with_ai
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_ai_confidence():
    """Test AI confidence analyzer with different token scenarios"""
    
    # Test 1: High confidence token (should get high score)
    high_confidence_token = {
        'name': 'HighConfidenceToken',
        'symbol': 'HCT',
        'address': 'HighConfTest123',
        'market_cap': 250000,
        'liquidity': 60000,
        'volume_24h': 500000,
        'age_hours': 4.0,
        'social_score': 85,
        'risk_level': 2,
        'tweet_count': 25,
        'unique_users': 18,
        'avg_engagement': 450,
        'engagement_ratio': 0.12,
        'volume_5min': 35000,
        'volume_30min_avg': 15000,
        'price_slope': 0.0003,
        'narrative_match': True,
        'holder_count': 1200,
        'trend_score': 2,
        'trend_direction': 'bullish',
        'lifecycle_stage': 'growth'
    }
    
    # Test 2: Low confidence token (should get low score)
    low_confidence_token = {
        'name': 'LowConfidenceToken',
        'symbol': 'LCT',
        'address': 'LowConfTest456',
        'market_cap': 50000,
        'liquidity': 8000,
        'volume_24h': 20000,
        'age_hours': 0.5,
        'social_score': 35,
        'risk_level': 5,
        'tweet_count': 3,
        'unique_users': 2,
        'avg_engagement': 50,
        'engagement_ratio': 0.02,
        'volume_5min': 2000,
        'volume_30min_avg': 1000,
        'price_slope': -0.0001,
        'narrative_match': False,
        'holder_count': 200,
        'trend_score': -2,
        'trend_direction': 'bearish',
        'lifecycle_stage': 'decline'
    }
    
    print("=== TESTING AI CONFIDENCE ANALYZER ===\n")
    
    # Test high confidence token
    print("🔍 Testing HIGH CONFIDENCE token...")
    try:
        high_result = analyze_token_with_ai(high_confidence_token)
        
        print(f"✅ High Confidence Results:")
        print(f"   - confidence_percentage: {high_result.get('confidence_percentage', 'MISSING')}")
        print(f"   - ml_confidence_used: {high_result.get('ml_confidence_used', 'MISSING')}")
        print(f"   - ai_reasoning: {high_result.get('ai_reasoning', 'MISSING')[:100]}...")
        print(f"   - historical_sample_size: {high_result.get('historical_sample_size', 'MISSING')}")
        print()
        
    except Exception as e:
        print(f"❌ High confidence test FAILED: {e}")
        print()
    
    # Test low confidence token
    print("🔍 Testing LOW CONFIDENCE token...")
    try:
        low_result = analyze_token_with_ai(low_confidence_token)
        
        print(f"✅ Low Confidence Results:")
        print(f"   - confidence_percentage: {low_result.get('confidence_percentage', 'MISSING')}")
        print(f"   - ml_confidence_used: {low_result.get('ml_confidence_used', 'MISSING')}")
        print(f"   - ai_reasoning: {low_result.get('ai_reasoning', 'MISSING')[:100]}...")
        print(f"   - historical_sample_size: {low_result.get('historical_sample_size', 'MISSING')}")
        print()
        
    except Exception as e:
        print(f"❌ Low confidence test FAILED: {e}")
        print()
    
    # Verify the AI is working properly
    try:
        high_conf = high_result.get('confidence_percentage', 50)
        low_conf = low_result.get('confidence_percentage', 50)
        high_ml = high_result.get('ml_confidence_used', False)
        low_ml = low_result.get('ml_confidence_used', False)
        
        print("🧠 AI CONFIDENCE ANALYSIS:")
        print(f"   High Confidence Token: {high_conf}% (ML used: {high_ml})")
        print(f"   Low Confidence Token: {low_conf}% (ML used: {low_ml})")
        
        if high_conf > low_conf and high_ml and low_ml:
            print("✅ AI CONFIDENCE SYSTEM IS WORKING - Correctly differentiating tokens!")
            return True
        elif high_conf == low_conf == 50:
            print("❌ AI CONFIDENCE SYSTEM IS BROKEN - Both tokens getting default 50%")
            return False
        else:
            print("⚠️ AI CONFIDENCE SYSTEM PARTIALLY WORKING - Check configuration")
            return False
            
    except Exception as e:
        print(f"❌ VERIFICATION FAILED: {e}")
        return False

if __name__ == "__main__":
    test_ai_confidence()