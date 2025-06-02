#!/usr/bin/env python3
"""
Test high conviction token to verify buy signal generation
"""

import logging
from decision_maker import IntelligentDecisionMaker

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_high_conviction_token():
    """Test a token designed to trigger a buy signal"""
    
    # Create a high-conviction token with strong social metrics
    high_conviction_token = {
        "name": "AI Pepe",
        "symbol": "AIPEPE", 
        "address": "TEST123",
        "market_cap": 45000,  # Good size
        "volume_24h": 15000,  # Strong volume/market cap ratio (33%)
        "liquidity": 25000,
        "age_hours": 8,  # Fresh token
        "risk_score": 1.5,  # Very safe
        
        # Strong social metrics (40% weight)
        "social": {
            "social_score": 90,
            "is_viable": True,
            "tweet_count": 25,
            "unique_users": 20,
            "avg_engagement": 1200,
            "details": {
                "mention_count_24h": 25,
                "engagement_24h": 30000,
                "sentiment_score": 80,
                "momentum_score": 85,
                "viral_score": 90,
                "unique_users": 20,
                "api_source": "TweetScout"
            }
        },
        
        # Strong liquidity lock (20% weight)
        "liquidity_lock": {
            "locked_percentage": 95,
            "burned_percentage": 70,
            "dev_holdings": 5,
            "lock_duration_days": 90,
            "is_safe": True
        }
    }
    
    logger.info("Testing high conviction token...")
    logger.info(f"Token: {high_conviction_token['name']} ({high_conviction_token['symbol']})")
    
    # Initialize decision maker
    decision_maker = IntelligentDecisionMaker()
    
    # Calculate conviction
    conviction_score, bullish_analysis = decision_maker.calculate_composite_conviction(high_conviction_token)
    logger.info(f"Conviction Score: {conviction_score}/100")
    logger.info(f"Analysis: {bullish_analysis}")
    
    # Make sniper decision
    decision, final_score, detailed_analysis = decision_maker.make_sniper_decision(high_conviction_token)
    
    logger.info(f"\n=== DECISION RESULTS ===")
    logger.info(f"Decision: {decision}")
    logger.info(f"Final Score: {final_score}")
    logger.info(f"Detailed Analysis: {detailed_analysis}")
    
    return decision == "BUY", final_score

def test_medium_conviction_token():
    """Test a medium conviction token that should SKIP"""
    
    medium_conviction_token = {
        "name": "Regular Token",
        "symbol": "REG",
        "address": "TEST456", 
        "market_cap": 25000,
        "volume_24h": 3000,  # Lower volume ratio (12%)
        "liquidity": 15000,
        "age_hours": 24,
        "risk_score": 3.5,
        
        # Medium social metrics
        "social": {
            "social_score": 65,
            "is_viable": True,
            "tweet_count": 12,
            "unique_users": 10,
            "avg_engagement": 400,
            "details": {
                "mention_count_24h": 12,
                "engagement_24h": 4800,
                "sentiment_score": 60,
                "momentum_score": 50,
                "viral_score": 40,
                "unique_users": 10
            }
        },
        
        # Medium liquidity lock
        "liquidity_lock": {
            "locked_percentage": 60,
            "burned_percentage": 30,
            "dev_holdings": 12,
            "lock_duration_days": 30,
            "is_safe": True
        }
    }
    
    logger.info(f"\nTesting medium conviction token...")
    logger.info(f"Token: {medium_conviction_token['name']} ({medium_conviction_token['symbol']})")
    
    decision_maker = IntelligentDecisionMaker()
    conviction_score, bullish_analysis = decision_maker.calculate_composite_conviction(medium_conviction_token)
    decision, final_score, detailed_analysis = decision_maker.make_sniper_decision(medium_conviction_token)
    
    logger.info(f"Conviction Score: {conviction_score}/100")
    logger.info(f"Decision: {decision}")
    
    return decision, final_score

if __name__ == "__main__":
    logger.info("Starting conviction scoring tests...")
    
    # Test high conviction token
    buy_signal, high_score = test_high_conviction_token()
    
    # Test medium conviction token  
    medium_decision, medium_score = test_medium_conviction_token()
    
    logger.info(f"\n=== TEST SUMMARY ===")
    logger.info(f"High conviction token: {high_score}/100 → {'BUY' if buy_signal else 'SKIP'}")
    logger.info(f"Medium conviction token: {medium_score}/100 → {medium_decision}")
    logger.info(f"Buy signal threshold: 85/100")
    
    if buy_signal:
        logger.info("✅ High conviction token would generate BUY signal!")
    else:
        logger.info("❌ High conviction token did not reach buy threshold")