#!/usr/bin/env python3
"""
Direct V2 Conviction Scoring Test for SALUTE Token
Test the complete V2 system with known SALUTE data
"""

import asyncio
import logging
from decision_maker import IntelligentDecisionMaker
from social_verification import SocialVerifier

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def test_salute_v2_scoring():
    """Test SALUTE token through complete V2 pipeline"""
    
    # Mock SALUTE token data based on previous logs
    salute_token_data = {
        "name": "SALUTE",
        "symbol": "Sal", 
        "market_cap": 21960,
        "price_change_1h": 5.2,  # Positive momentum
        "price_change_24h": 12.8,
        "address": "mock_address_for_test"
    }
    
    logger.info("🧪 Testing SALUTE V2 Conviction Scoring System")
    logger.info(f"📊 Mock token data: {salute_token_data}")
    
    # Initialize components
    social_verifier = SocialVerifier()
    decision_maker = IntelligentDecisionMaker()
    
    # Test social verification first
    logger.info("🔍 Testing social verification...")
    is_viable, social_details = await social_verifier.verify_token_social(salute_token_data)
    
    logger.info(f"✅ Social verification result: {is_viable}")
    logger.info(f"📊 Social details keys: {list(social_details.keys())}")
    logger.info(f"📈 Social details: {social_details}")
    
    if is_viable:
        # Apply data mapping logic from main.py
        salute_token_data["tweet_count"] = social_details.get("tweet_count", 0)
        salute_token_data["unique_users"] = social_details.get("unique_users", 0)
        salute_token_data["avg_engagement"] = social_details.get("avg_engagement", 0)
        salute_token_data["engagement_ratio"] = social_details.get("engagement_ratio", 0)
        salute_token_data["volume_5min"] = social_details.get("volume_5min", 0)
        salute_token_data["volume_30min_avg"] = social_details.get("volume_30min_avg", 1)
        
        # Chart momentum
        price_change_1h = salute_token_data.get("price_change_1h", 0)
        price_change_24h = salute_token_data.get("price_change_24h", 0)
        positive_momentum = (price_change_1h > 0) or (price_change_24h > 0)
        salute_token_data["price_slope"] = 1 if positive_momentum else 0
        
        # Narrative matching
        trending_keywords = ["ai", "trump", "cease", "valeria", "giga", "bitcoin", "solana", "pump", "nuke", "speed", "zoom", "bot", "salute", "minecraft"]
        token_name_lower = salute_token_data.get("name", "").lower()
        salute_token_data["narrative_match"] = any(kw in token_name_lower for kw in trending_keywords)
        
        # Debug the mapped data
        logger.info("🔧 V2 Conviction Input Data:")
        logger.info(f"  📊 tweet_count: {salute_token_data.get('tweet_count')}")
        logger.info(f"  👥 unique_users: {salute_token_data.get('unique_users')}")
        logger.info(f"  🔥 avg_engagement: {salute_token_data.get('avg_engagement')}")
        logger.info(f"  📈 engagement_ratio: {salute_token_data.get('engagement_ratio')}")
        logger.info(f"  💰 volume_5min: {salute_token_data.get('volume_5min')}")
        logger.info(f"  📊 volume_30min_avg: {salute_token_data.get('volume_30min_avg')}")
        logger.info(f"  📈 price_slope: {salute_token_data.get('price_slope')}")
        logger.info(f"  🏷️ narrative_match: {salute_token_data.get('narrative_match')}")
        
        # Test V2 conviction scoring
        logger.info("🎯 Testing V2 Conviction Scoring...")
        conviction_score = decision_maker.calculate_additive_conviction(salute_token_data)
        
        logger.info(f"🎯 Final Conviction Score: {conviction_score}/12")
        
        # Test signal decision
        if conviction_score >= 10:
            signal_type = "SNIPER"
        elif conviction_score >= 6:
            signal_type = "EARLY ENTRY"
        else:
            signal_type = "SKIP"
            
        logger.info(f"🚨 Signal Decision: {signal_type}")
        
    else:
        logger.error("❌ Social verification failed - cannot test V2 scoring")

if __name__ == "__main__":
    asyncio.run(test_salute_v2_scoring())