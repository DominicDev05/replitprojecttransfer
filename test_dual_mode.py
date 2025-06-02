#!/usr/bin/env python3
"""
Test Dual-Mode Signal System

This script tests both Sniper Mode (85+ conviction) and Early Entry Mode (70-84 conviction + filters)
to ensure the routing works correctly.
"""

import logging
from decision_maker import IntelligentDecisionMaker

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_test_token(conviction_level="high", market_cap=50000, lock_percent=80, risk_score=2.5):
    """Create test token data for different scenarios"""
    
    import datetime
    # Create timestamp for 2 hours ago (120 minutes)
    created_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=120)
    
    base_token = {
        "name": f"TestCoin {conviction_level.title()}",
        "symbol": f"TEST{conviction_level.upper()}",
        "address": "TestAddress123456789",
        "market_cap": market_cap,
        "risk_score": risk_score,
        "volume_5min": 35000,
        "age_minutes": 120,
        "created_at": created_time.isoformat(),
        "liquidity_lock": {
            "locked_percentage": lock_percent,
            "burned_percentage": 50.0,
            "dev_holdings": 8.0,
            "lock_duration_days": 60,
            "is_safe": True
        },
        "social": {
            "verification_status": "PASS",
            "mention_count_24h": 25,
            "tweet_count": 25,
            "details": {
                "engagement_24h": 2500,
                "mention_count_24h": 25,
                "user_count": 15,
                "positive_sentiment": 0.8,
                "avg_followers": 1500
            }
        }
    }
    
    # Adjust social metrics based on conviction level
    if conviction_level == "sniper":
        # High social activity for sniper mode
        base_token["social"]["mention_count_24h"] = 50
        base_token["social"]["tweet_count"] = 50
        base_token["social"]["details"]["engagement_24h"] = 5000
        base_token["social"]["details"]["user_count"] = 30
        base_token["market_cap"] = 40000  # Smaller cap for higher conviction
        
    elif conviction_level == "early":
        # Moderate social activity for early entry
        base_token["social"]["mention_count_24h"] = 20
        base_token["social"]["tweet_count"] = 20
        base_token["social"]["details"]["engagement_24h"] = 2000
        base_token["social"]["details"]["user_count"] = 12
        
    elif conviction_level == "low":
        # Low social activity - should fail
        base_token["social"]["mention_count_24h"] = 8
        base_token["social"]["tweet_count"] = 8
        base_token["social"]["details"]["engagement_24h"] = 800
        base_token["social"]["details"]["user_count"] = 6
        
    return base_token

def test_dual_mode_system():
    """Test the dual-mode decision system"""
    
    logger.info("=== TESTING DUAL-MODE SIGNAL SYSTEM ===")
    
    decision_maker = IntelligentDecisionMaker()
    
    # Test 1: Sniper Mode (High Conviction)
    logger.info("\n1. TESTING SNIPER MODE (Expected: BUY + sniper)")
    sniper_token = create_test_token("sniper")
    decision, signal_type, conviction, analysis = decision_maker.make_dual_mode_decision(sniper_token)
    logger.info(f"Result: {decision} | Type: {signal_type} | Conviction: {conviction}/100")
    logger.info(f"Analysis: {analysis}")
    
    # Test 2: Early Entry Mode (Medium Conviction + Good Filters)
    logger.info("\n2. TESTING EARLY ENTRY MODE (Expected: BUY + early_entry)")
    early_token = create_test_token("early", market_cap=60000, lock_percent=70, risk_score=3.0)
    decision, signal_type, conviction, analysis = decision_maker.make_dual_mode_decision(early_token)
    logger.info(f"Result: {decision} | Type: {signal_type} | Conviction: {conviction}/100")
    logger.info(f"Analysis: {analysis}")
    
    # Test 3: Early Entry Fail - High Risk
    logger.info("\n3. TESTING EARLY ENTRY FAIL - HIGH RISK (Expected: SKIP)")
    risky_token = create_test_token("early", market_cap=50000, lock_percent=70, risk_score=5.0)
    decision, signal_type, conviction, analysis = decision_maker.make_dual_mode_decision(risky_token)
    logger.info(f"Result: {decision} | Type: {signal_type} | Conviction: {conviction}/100")
    logger.info(f"Analysis: {analysis}")
    
    # Test 4: Early Entry Fail - Market Cap Too High
    logger.info("\n4. TESTING EARLY ENTRY FAIL - HIGH MARKET CAP (Expected: SKIP)")
    expensive_token = create_test_token("early", market_cap=100000, lock_percent=70, risk_score=2.0)
    decision, signal_type, conviction, analysis = decision_maker.make_dual_mode_decision(expensive_token)
    logger.info(f"Result: {decision} | Type: {signal_type} | Conviction: {conviction}/100")
    logger.info(f"Analysis: {analysis}")
    
    # Test 5: Low Conviction - Should Fail Both
    logger.info("\n5. TESTING LOW CONVICTION (Expected: SKIP)")
    low_token = create_test_token("low")
    decision, signal_type, conviction, analysis = decision_maker.make_dual_mode_decision(low_token)
    logger.info(f"Result: {decision} | Type: {signal_type} | Conviction: {conviction}/100")
    logger.info(f"Analysis: {analysis}")
    
    logger.info("\n=== DUAL-MODE TESTING COMPLETE ===")

if __name__ == "__main__":
    test_dual_mode_system()