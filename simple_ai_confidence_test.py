#!/usr/bin/env python3
"""
Simple test of AI confidence integration in conviction scoring
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import logging
from V2_conviction_scoring_complete import calculate_additive_conviction

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_conviction_with_ai():
    """Test conviction scoring with AI confidence integration"""
    
    print("=== SIMPLE AI CONFIDENCE INTEGRATION TEST ===\n")
    
    # Strong token that should get good AI confidence
    strong_token = {
        'name': 'StrongTestToken',
        'symbol': 'STT',
        'address': 'StrongTestAddress123',
        'market_cap': 200000,
        'liquidity': 50000,
        'volume_24h': 400000,
        'age_hours': 4.0,
        'social_score': 80,
        'risk_level': 2,
        
        # V2 Conviction factors - strong
        'tweet_count': 25,
        'unique_users': 18,
        'avg_engagement': 420,
        'engagement_ratio': 0.12,
        'volume_5min': 35000,
        'volume_30min_avg': 16000,
        'price_slope': 0.0003,
        'narrative_match': True,
        'holder_count': 1400,
        
        # Chart analysis
        'trend_score': 2,
        'trend_direction': 'bullish',
        'lifecycle_stage': 'growth',
        
        'project_age_hours': 4.0,
        'token_name': 'StrongTestToken'
    }
    
    print("🔍 Testing conviction scoring with AI confidence for strong token...")
    print(f"   Token: {strong_token['name']}")
    print(f"   Market Cap: ${strong_token['market_cap']:,}")
    print(f"   Social Score: {strong_token['social_score']}")
    print()
    
    # Test conviction scoring (should trigger AI confidence analysis)
    try:
        conviction_score = calculate_additive_conviction(strong_token)
        
        print(f"✅ Conviction Scoring Complete:")
        print(f"   Conviction Score: {conviction_score}")
        print()
        
        # Check if AI confidence fields were added
        ai_confidence = strong_token.get('confidence_percentage', 'MISSING')
        ml_used = strong_token.get('ml_confidence_used', 'MISSING')
        ai_reasoning = strong_token.get('ai_reasoning', 'MISSING')
        historical_sample = strong_token.get('historical_sample_size', 'MISSING')
        
        print(f"🤖 AI Confidence Fields:")
        print(f"   confidence_percentage: {ai_confidence}")
        print(f"   ml_confidence_used: {ml_used}")
        print(f"   historical_sample_size: {historical_sample}")
        print(f"   ai_reasoning: {str(ai_reasoning)[:100]}...")
        print()
        
        # Verify AI integration is working
        if ml_used == True and isinstance(ai_confidence, (int, float)) and ai_confidence != 50:
            print("✅ SUCCESS: AI confidence integration is working!")
            print(f"   - AI generated confidence: {ai_confidence}%")
            print(f"   - ML was used: {ml_used}")
            print(f"   - Historical data: {historical_sample} samples")
            return True
        else:
            print("❌ FAILURE: AI confidence integration is not working")
            print(f"   - Expected ml_confidence_used=True, got: {ml_used}")
            print(f"   - Expected real confidence ≠ 50, got: {ai_confidence}")
            return False
            
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = test_conviction_with_ai()
    
    if success:
        print("\n🎉 AI CONFIDENCE INTEGRATION IS WORKING!")
        print("When new token discovery runs, AI confidence should work properly.")
    else:
        print("\n🚨 AI CONFIDENCE INTEGRATION NEEDS FIXING!")
        print("The conviction scoring system is not calling the AI analyzer properly.")