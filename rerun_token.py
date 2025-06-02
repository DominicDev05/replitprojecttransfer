#!/usr/bin/env python3
"""
Rerun token through decision pipeline
"""

import logging
from decision_maker import IntelligentDecisionMaker

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("rerun_token")

# Test token data - designed to meet high conviction thresholds
token_data = {
    "name": "Trump AI",  # Should match trending keywords
    "symbol": "TRUMP", 
    "address": "BLQ1xDcRoKQKm8rNhWQgLdz6Gc3mYj8YhYzUDJYhpump",
    "market_cap": 25000,  # Good range for meme tokens
    "volume_24h": 20000,  # High volume for market cap (80% ratio)
    "volume_5m": 3000,    # Strong recent activity
    "age_hours": 3.2,     # From logs
    "risk_score": 1.5,    # Excellent security score
    "social": {
        "verification_status": "PASS",
        "mention_count_24h": 45,  # High tweet count
        "unique_users_24h": 20,   # Good user count
        "avg_engagement_per_post": 3656.5,
        "social_score": 85,
        "details": {
            "tweets": [
                {"text": "Trump AI memecoin going viral on crypto twitter"}
            ]
        }
    },
    "liquidity": {
        "locked_percent": 90,  # Excellent liquidity lock
        "lock_duration_days": 365,  # Locked for a year
        "dev_holdings_percent": 8   # Low dev holdings
    }
}

def main():
    logger.info("Rerunning token through decision pipeline...")
    
    # Initialize decision maker
    decision_maker = IntelligentDecisionMaker()
    
    # First, let's see the detailed conviction calculation
    conviction_score, bullish_analysis = decision_maker.calculate_composite_conviction(token_data)
    
    logger.info(f"Detailed Conviction Analysis:")
    logger.info(f"Conviction Score: {conviction_score}/100")
    logger.info(f"Bullish Analysis: {bullish_analysis}")
    
    # Run sniper decision
    decision, final_score, analysis = decision_maker.make_sniper_decision(token_data)
    
    logger.info(f"Final Decision: {decision}")
    logger.info(f"Final Score: {final_score}")
    logger.info(f"Final Analysis: {analysis}")
    
    return decision, final_score, analysis

if __name__ == "__main__":
    main()