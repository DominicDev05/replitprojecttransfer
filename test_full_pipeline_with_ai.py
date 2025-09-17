#!/usr/bin/env python3
"""
Test the full token discovery pipeline with AI confidence integration
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import logging
import asyncio
from V2_conviction_scoring_complete import make_dual_mode_decision
from unified_sender import signal_bus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_full_pipeline():
    """Test the full pipeline with AI confidence analysis"""
    
    print("=== TESTING FULL PIPELINE WITH AI CONFIDENCE ===\n")
    
    # Test token data that should trigger signal generation  
    test_token = {
        'name': 'TestAIToken',
        'symbol': 'TAI',
        'address': 'TestAITokenAddress123',
        'market_cap': 180000,  # Good market cap
        'liquidity': 45000,    # Good liquidity
        'volume_24h': 350000,  # Good volume
        'age_hours': 3.2,      # Good age
        'social_score': 75,    # Good social score
        'risk_level': 2,       # Low risk
        
        # V2 Conviction factors
        'tweet_count': 22,             # ≥15 for +2 points
        'unique_users': 15,            # ≥10 for +2 points
        'avg_engagement': 380,         # ≥300 for +2 points
        'engagement_ratio': 0.11,      # ≥0.10 for +1 point
        'volume_5min': 32000,          # ≥30K for +2 points
        'volume_30min_avg': 15000,     # For volume spike calculation
        'price_slope': 0.0002,         # >0 for +2 points
        'narrative_match': True,       # +1 point
        'holder_count': 1350,          # >1K for +1 point
        
        # Chart analysis (mandatory)
        'trend_score': 2,
        'trend_direction': 'bullish',
        'lifecycle_stage': 'growth',
        
        # Additional data
        'project_age_hours': 3.2,
        'token_name': 'TestAIToken'
    }
    
    print("🔍 Testing token with strong fundamentals...")
    print(f"   Market Cap: ${test_token['market_cap']:,}")
    print(f"   Liquidity: ${test_token['liquidity']:,}")
    print(f"   Tweet Count: {test_token['tweet_count']}")
    print(f"   Unique Users: {test_token['unique_users']}")
    print(f"   Avg Engagement: {test_token['avg_engagement']}")
    print(f"   Volume 5min: ${test_token['volume_5min']:,}")
    print(f"   Chart Trend: {test_token['trend_direction']} (score: {test_token['trend_score']})")
    print()
    
    # Test V2 conviction scoring with AI confidence
    print("🎯 Running V2 conviction scoring with AI confidence...")
    try:
        decision, signal_type, conviction_score, analysis = make_dual_mode_decision(test_token)
        
        print(f"✅ V2 Conviction Results:")
        print(f"   Decision: {decision}")
        print(f"   Signal Type: {signal_type}")
        print(f"   Conviction Score: {conviction_score}")
        print(f"   Analysis: {analysis[:200]}...")
        print()
        
        # Check AI confidence fields
        ai_confidence = test_token.get('confidence_percentage', 'MISSING')
        ml_used = test_token.get('ml_confidence_used', 'MISSING')
        ai_reasoning = test_token.get('ai_reasoning', 'MISSING')
        historical_sample = test_token.get('historical_sample_size', 'MISSING')
        
        print(f"🤖 AI Confidence Results:")
        print(f"   Confidence Percentage: {ai_confidence}")
        print(f"   ML Confidence Used: {ml_used}")
        print(f"   Historical Sample Size: {historical_sample}")
        print(f"   AI Reasoning: {str(ai_reasoning)[:150]}...")
        print()
        
        # Verification
        success = True
        if ai_confidence == 'MISSING' or ai_confidence == 50.0:
            print("❌ FAILURE: AI confidence not calculated or using default 50%")
            success = False
        
        if ml_used != True:
            print(f"❌ FAILURE: ML not used (ml_confidence_used = {ml_used})")
            success = False
        
        if historical_sample == 'MISSING' or historical_sample == 0:
            print(f"❌ FAILURE: No historical sample found ({historical_sample})")
            success = False
        
        if decision == "BUY" and success:
            print("✅ SUCCESS: Full pipeline working with AI confidence!")
            print(f"   - Conviction Score: {conviction_score}")
            print(f"   - AI Confidence: {ai_confidence}%")
            print(f"   - Signal Type: {signal_type}")
            print(f"   - ML Used: {ml_used}")
            
            # Test signal sending (dry run)
            print("\n📡 Testing signal generation...")
            signal_data = {
                'token_name': test_token['name'],
                'token_symbol': test_token['symbol'],
                'token_address': test_token['address'],
                'signal_type': signal_type,
                'conviction_score': conviction_score,
                'confidence_percentage': ai_confidence,
                'market_cap_at_signal': test_token['market_cap'],
                'liquidity_at_signal': test_token['liquidity'],
                'ml_confidence_used': ml_used,
                'ai_reasoning': ai_reasoning
            }
            
            print(f"   Signal would be sent with:")
            print(f"   - ml_confidence_used: {signal_data['ml_confidence_used']}")
            print(f"   - confidence_percentage: {signal_data['confidence_percentage']}")
            print(f"   - conviction_score: {signal_data['conviction_score']}")
            
            return True
            
        elif decision == "SKIP":
            print(f"⚠️ Token was skipped: {analysis}")
            return False
            
        else:
            print("❌ FAILURE: Pipeline not working correctly")
            return False
            
    except Exception as e:
        print(f"❌ PIPELINE TEST FAILED: {e}")
        import traceback
        print(f"Traceback: {traceback.format_exc()}")
        return False

async def test_weak_token():
    """Test with a token that should get low AI confidence"""
    
    print("\n=== TESTING WEAK TOKEN (Should get low AI confidence) ===\n")
    
    weak_token = {
        'name': 'WeakToken',
        'symbol': 'WEAK',
        'address': 'WeakTokenAddress456',
        'market_cap': 75000,   # Low market cap
        'liquidity': 12000,    # Low liquidity
        'volume_24h': 25000,   # Low volume
        'age_hours': 0.8,      # Very new
        'social_score': 40,    # Low social score
        'risk_level': 4,       # High risk
        
        # V2 Conviction factors - mostly weak
        'tweet_count': 8,              # <15, no points
        'unique_users': 5,             # <10, no points
        'avg_engagement': 120,         # <300, no points
        'engagement_ratio': 0.05,      # <0.10, no points
        'volume_5min': 8000,           # <30K, no points
        'volume_30min_avg': 4000,      # Low average
        'price_slope': -0.0001,        # Negative, no points
        'narrative_match': False,      # No points
        'holder_count': 300,           # <1K, no points
        
        # Chart analysis (mandatory)
        'trend_score': -1,
        'trend_direction': 'bearish',
        'lifecycle_stage': 'decline',
        
        # Additional data
        'project_age_hours': 0.8,
        'token_name': 'WeakToken'
    }
    
    print("🔍 Testing weak token...")
    try:
        decision, signal_type, conviction_score, analysis = make_dual_mode_decision(weak_token)
        
        # Check AI confidence fields
        ai_confidence = weak_token.get('confidence_percentage', 'MISSING')
        ml_used = weak_token.get('ml_confidence_used', 'MISSING')
        
        print(f"✅ Weak Token Results:")
        print(f"   Decision: {decision}")
        print(f"   Conviction Score: {conviction_score}")
        print(f"   AI Confidence: {ai_confidence}%")
        print(f"   ML Used: {ml_used}")
        
        if ai_confidence != 'MISSING' and ml_used == True and isinstance(ai_confidence, (int, float)):
            print(f"✅ AI confidence working for weak token: {ai_confidence}%")
            return True
        else:
            print(f"❌ AI confidence failed for weak token")
            return False
            
    except Exception as e:
        print(f"❌ Weak token test failed: {e}")
        return False

async def main():
    """Run all tests"""
    print("🧪 TESTING FULL PIPELINE WITH AI CONFIDENCE INTEGRATION\n")
    
    strong_result = await test_full_pipeline()
    weak_result = await test_weak_token()
    
    print("\n" + "="*60)
    print("FINAL RESULTS:")
    print(f"Strong Token Test: {'✅ PASS' if strong_result else '❌ FAIL'}")
    print(f"Weak Token Test: {'✅ PASS' if weak_result else '❌ FAIL'}")
    
    if strong_result and weak_result:
        print("\n🎉 ALL TESTS PASSED - AI confidence integration is working!")
        print("The issue is that new token discovery is not running frequently.")
        print("When discovery runs, AI confidence should work correctly.")
    else:
        print("\n🚨 TESTS FAILED - AI confidence integration needs fixing")
    
    return strong_result and weak_result

if __name__ == "__main__":
    asyncio.run(main())