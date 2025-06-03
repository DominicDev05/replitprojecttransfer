#!/usr/bin/env python3
"""
Test script to verify the volume spike fix in V2 conviction scoring
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from decision_maker import IntelligentDecisionMaker

def test_volume_spike_fix():
    """Test the volume spike logic with catsweater data"""
    print("🧪 Testing Volume Spike Fix")
    print("=" * 50)
    
    # Initialize decision maker
    decision_maker = IntelligentDecisionMaker()
    
    # Test data from catsweater logs
    catsweater_data = {
        "name": "catsweater",
        "symbol": "SWEATER", 
        "address": "BV9MAwEXi9oDBidVDoE2NjJGfaSKJCGAbop3NM2dpump",
        "market_cap": 3587,
        "tweet_count": 19,
        "unique_users": 17,
        "avg_engagement": 29.842105263157894,
        "engagement_ratio": 0.029842105263157895,
        "volume_5min": 3.587,  # This is the key test - should trigger volume spike
        "volume_30min_avg": 1.7935,
        "price_slope": 0,
        "narrative_match": False,
        "token_name": "catsweater"
    }
    
    print("📊 Test Data:")
    print(f"   volume_5min: {catsweater_data['volume_5min']}")
    print(f"   volume_30min_avg: {catsweater_data['volume_30min_avg']}")
    print(f"   2x avg: {2 * catsweater_data['volume_30min_avg']}")
    print(f"   Should trigger: {catsweater_data['volume_5min']} > {2 * catsweater_data['volume_30min_avg']} = {catsweater_data['volume_5min'] > 2 * catsweater_data['volume_30min_avg']}")
    print()
    
    # Test V2 conviction scoring
    print("🎯 Running V2 Conviction Scoring:")
    print("-" * 30)
    
    conviction_score = decision_maker.calculate_additive_conviction(catsweater_data)
    
    print()
    print("📊 RESULTS:")
    print(f"   Final Conviction Score: {conviction_score}/12")
    print(f"   Expected: 4/12 (Unique Users: 2 + Volume Spike: 2)")
    print(f"   Volume Spike Fixed: {'✅ YES' if conviction_score >= 4 else '❌ NO'}")
    
    return conviction_score

if __name__ == "__main__":
    test_volume_spike_fix()