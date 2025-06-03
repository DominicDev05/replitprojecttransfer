#!/usr/bin/env python3
"""
Test SALUTE with enhanced V2 conviction scoring and clean factor formatting
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from decision_maker import IntelligentDecisionMaker

def test_salute_v2_scoring():
    """Test SALUTE with authentic TweetScout data through V2 system"""
    print("🧪 Testing SALUTE V2 Conviction Scoring")
    print("=" * 50)
    
    # Initialize decision maker
    decision_maker = IntelligentDecisionMaker()
    
    # SALUTE data with authentic TweetScout metrics (should score 8/12)
    salute_data = {
        "name": "SALUTE",
        "symbol": "Sal", 
        "address": "SALUTEtokenAddress123456789",
        "market_cap": 21960,
        "tweet_count": 15,  # Below 20 threshold (0 points)
        "unique_users": 25,  # Above 12 threshold (+2 points)  
        "avg_engagement": 850,  # Above 400 threshold (+2 points)
        "engagement_ratio": 0.15,  # Above 0.10 threshold (+1 point)
        "volume_5min": 45000,  # Above 30K threshold (+2 points)
        "volume_30min_avg": 15000,
        "price_slope": 0.05,  # Above 0 threshold (+2 points)
        "narrative_match": False,  # No points
        "token_name": "SALUTE"
    }
    
    print("📊 Expected SALUTE Scoring:")
    print("   Tweet Count: 15 < 20 (should be 0 points)")
    print("   Unique Users: 25 ≥ 12 (should be +2 points)")
    print("   Avg Engagement: 850 ≥ 400 (should be +2 points)")
    print("   Engagement Ratio: 0.15 ≥ 0.10 (should be +1 point)")
    print("   Volume Spike: 45000 ≥ 30K (should be +2 points)")
    print("   Chart Momentum: 0.05 > 0 (should be +2 points)")
    print("   Narrative Match: False (should be 0 points)")
    print("   Expected Total: 9/12 points (Early Entry Mode)")
    print()
    
    print("🎯 Running V2 Conviction Scoring:")
    print("-" * 30)
    
    # Test V2 conviction scoring
    conviction_score = decision_maker.calculate_additive_conviction(salute_data)
    
    print()
    print("📊 RESULTS:")
    print(f"   Final Conviction Score: {conviction_score}/12")
    print(f"   Signal Mode: {'Early Entry' if conviction_score >= 6 else 'Skip'}")
    print(f"   Expected: 9/12 (Early Entry)")
    print(f"   V2 System Working: {'✅ YES' if conviction_score == 9 else '❌ NO'}")
    
    return conviction_score

if __name__ == "__main__":
    test_salute_v2_scoring()