#!/usr/bin/env python3
"""
Simple V2 Conviction Scoring Test
"""

import json
import time
import logging
from decision_maker import IntelligentDecisionMaker

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_v2_scoring():
    """Test V2 scoring system with sample data"""
    decision_maker = IntelligentDecisionMaker()
    
    # Sample token data for testing
    test_tokens = [
        {
            'name': 'High Score Token',
            'symbol': 'HIGH',
            'social_metrics': {
                'tweet_count': 35,      # +2 points (>20)
                'unique_users': 18,     # +2 points (>12)
                'avg_engagement': 500,  # +2 points (>400)
                'engagement_ratio': 0.15, # +1 point (>0.10)
                'army_tag': False,
                'narrative_match': True  # +1 point
            },
            'volume_metrics': {
                'volume_5m': 35000,     # +2 points (spike)
                'avg_volume': 15000
            },
            'chart_momentum': 'positive'  # +2 points
        },
        {
            'name': 'Medium Score Token',
            'symbol': 'MED',
            'social_metrics': {
                'tweet_count': 15,      # 0 points (<20)
                'unique_users': 14,     # +2 points (>12)
                'avg_engagement': 300,  # 0 points (<400)
                'engagement_ratio': 0.08, # 0 points (<0.10)
                'army_tag': True,       # +1 point
                'narrative_match': False # 0 points
            },
            'volume_metrics': {
                'volume_5m': 25000,     # +2 points (spike)
                'avg_volume': 12000
            },
            'chart_momentum': 'positive'  # +2 points
        },
        {
            'name': 'Low Score Token',
            'symbol': 'LOW',
            'social_metrics': {
                'tweet_count': 8,       # 0 points (<20)
                'unique_users': 6,      # 0 points (<12)
                'avg_engagement': 200,  # 0 points (<400)
                'engagement_ratio': 0.05, # 0 points (<0.10)
                'army_tag': False,      # 0 points
                'narrative_match': False # 0 points
            },
            'volume_metrics': {
                'volume_5m': 8000,      # 0 points (no spike)
                'avg_volume': 9000
            },
            'chart_momentum': 'flat'     # 0 points
        }
    ]
    
    logger.info("Testing V2 Conviction Scoring System")
    logger.info("=" * 50)
    
    results = []
    
    for token in test_tokens:
        try:
            score = decision_maker.calculate_conviction_score_v2(token)
            
            # Determine signal type
            if score >= 10:
                signal_type = "SNIPER MODE"
            elif score >= 6:
                signal_type = "EARLY ENTRY"
            else:
                signal_type = "Below Threshold"
            
            result = {
                'name': token['name'],
                'score': score,
                'signal_type': signal_type
            }
            results.append(result)
            
            logger.info(f"Token: {token['name']}")
            logger.info(f"Score: {score}/12 points")
            logger.info(f"Signal: {signal_type}")
            logger.info("-" * 30)
            
        except Exception as e:
            logger.error(f"Error testing {token['name']}: {e}")
    
    return results

if __name__ == "__main__":
    results = test_v2_scoring()
    
    # Summary
    print("\nV2 SCORING TEST RESULTS:")
    print("=" * 30)
    for result in results:
        print(f"{result['name']}: {result['score']}/12 - {result['signal_type']}")