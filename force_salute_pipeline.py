#!/usr/bin/env python3
"""
Force SALUTE Token Through Complete Pipeline
Inject SALUTE directly into the main processing pipeline with real data
"""

import asyncio
import json
import logging
from main import process_token_through_pipeline
from decision_maker import IntelligentDecisionMaker
from social_verification import SocialVerifier
import time

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def force_salute_through_pipeline():
    """Force SALUTE through the complete pipeline"""
    
    # Create realistic SALUTE token data
    salute_token_data = {
        "name": "SALUTE",
        "symbol": "Sal",
        "address": "mock_salute_address_for_pipeline_test",
        "market_cap": 21960,
        "price": 0.000021960,
        "price_change_1h": 5.2,
        "price_change_24h": 12.8,
        "volume_24h": 45000,
        "volume_5m": 2500,
        "created_at": time.time() - (6 * 3600),  # 6 hours ago
        "age_hours": 6,
        "liquidity": 15000,
        "platform": "pump.fun"
    }
    
    logger.info("🧪 Forcing SALUTE through complete V2 pipeline")
    logger.info(f"📊 Token data: {salute_token_data}")
    
    # Initialize components
    social_verifier = SocialVerifier()
    decision_maker = IntelligentDecisionMaker()
    
    # Simulate the complete pipeline flow from main.py
    
    # Stage 1: Security verification (simulate passing)
    logger.info("🔒 Stage 1: Security verification...")
    is_safe = True
    risk_score = 3.5
    details = {"risk_score": risk_score, "source": "AlphaMemeAnalyzer", "risk_factors": []}
    logger.info(f"✅ Security passed: Risk {risk_score}/10")
    
    # Stage 2: Liquidity lock verification (simulate passing)
    logger.info("🔒 Stage 2: Liquidity lock verification...")
    logger.info("✅ Liquidity lock passed")
    
    # Stage 3: Social verification (real data)
    logger.info("🐦 Stage 3: Social verification...")
    is_socially_viable, social_details = await social_verifier.verify_token_social(salute_token_data)
    
    logger.info(f"📊 Social verification result: {is_socially_viable}")
    logger.info(f"📈 Social details: {social_details}")
    
    if is_socially_viable:
        # Apply the same data mapping from main.py
        social_score = social_details.get("social_score", 0)
        salute_token_data["social"] = {
            "social_score": social_score,
            "is_viable": True,
            "tweet_count": social_details.get("tweet_count", 0),
            "unique_users": social_details.get("unique_users", 0),
            "avg_engagement": social_details.get("avg_engagement", 0),
            "details": social_details
        }
        
        salute_token_data["social_verification_score"] = social_score
        
        # Map social data to top-level fields for V2 conviction scoring
        salute_token_data["tweet_count"] = social_details.get("tweet_count", 0)
        salute_token_data["unique_users"] = social_details.get("unique_users", 0)
        salute_token_data["avg_engagement"] = social_details.get("avg_engagement", 0)
        salute_token_data["engagement_ratio"] = social_details.get("engagement_ratio", 0)
        salute_token_data["token_name"] = salute_token_data.get("name", "")
        
        # Add volume data for V2 scoring
        salute_token_data["volume_5min"] = social_details.get("volume_5min", 0)
        salute_token_data["volume_30min_avg"] = social_details.get("volume_30min_avg", 1)
        
        # Add chart momentum
        price_change_1h = salute_token_data.get("price_change_1h", 0)
        price_change_24h = salute_token_data.get("price_change_24h", 0)
        positive_momentum = (price_change_1h > 0) or (price_change_24h > 0)
        salute_token_data["price_slope"] = 1 if positive_momentum else 0
        
        # Add narrative matching
        trending_keywords = ["ai", "trump", "cease", "valeria", "giga", "bitcoin", "solana", "pump", "nuke", "speed", "zoom", "bot", "salute", "minecraft"]
        token_name_lower = salute_token_data.get("name", "").lower()
        salute_token_data["narrative_match"] = any(kw in token_name_lower for kw in trending_keywords)
        
        # Debug logging
        logger.info("🔧 V2 Conviction Input Data:")
        logger.info(f"  📊 tweet_count: {salute_token_data.get('tweet_count')}")
        logger.info(f"  👥 unique_users: {salute_token_data.get('unique_users')}")
        logger.info(f"  🔥 avg_engagement: {salute_token_data.get('avg_engagement')}")
        logger.info(f"  📈 engagement_ratio: {salute_token_data.get('engagement_ratio')}")
        logger.info(f"  💰 volume_5min: {salute_token_data.get('volume_5min')}")
        logger.info(f"  📊 volume_30min_avg: {salute_token_data.get('volume_30min_avg')}")
        logger.info(f"  📈 price_slope: {salute_token_data.get('price_slope')}")
        logger.info(f"  🏷️ narrative_match: {salute_token_data.get('narrative_match')}")
        
        # Stage 4: Decision making (dual-mode)
        logger.info("🎯 Stage 4: Dual-mode decision making...")
        decision, signal_type, conviction_score, detailed_analysis = decision_maker.make_dual_mode_decision(salute_token_data)
        
        logger.info(f"🎯 DUAL MODE RESULT: {decision} ({signal_type}) | Conviction: {conviction_score}/12")
        logger.info(f"📊 Analysis: {detailed_analysis}")
        
        if decision == "BUY":
            logger.info(f"🚨 SIGNAL GENERATED: {signal_type.upper()} for SALUTE")
            logger.info(f"📊 Conviction Score: {conviction_score}/12 points")
            logger.info("🚀 Ready for Telegram signal transmission")
        else:
            logger.info(f"❌ No signal generated: {detailed_analysis}")
    else:
        logger.error("❌ Social verification failed - cannot proceed to decision making")

if __name__ == "__main__":
    asyncio.run(force_salute_through_pipeline())