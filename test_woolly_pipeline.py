#!/usr/bin/env python3
"""
Test script for processing the Woolly token through the entire pipeline
to verify the decision stage integration.
"""

import os
import sys
import json
import asyncio
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_woolly_pipeline")

# Add parent directory to path to import modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ultimate_pipeline import UltimatePipeline, QueueTypes
from token_registry import TokenRegistry

# Sample Woolly token data
WOOLLY_TOKEN = {
    "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
    "name": "Woolly",
    "symbol": "WOOLLY",
    "description": "New X Crypto Account",
    "price": 0.0000432,  # Example price
    "market_cap": 524223.00,
    "volume_5m": 3183.3,
    "volume_24h": 48305.23,
    "liquidity": 215000.0,
    "age_hours": 48.6,
    "discovered_at": datetime.now().isoformat(),
    "security": {
        "passed": True,
        "score": 85,
        "risk_level": "low",
        "honeypot_risk": "no",
        "contract_verified": True
    },
    "social": {
        "twitter_followers": 3250,
        "twitter_mentions": 48,
        "twitter_verified": True,
        "engagement_rate": 0.58,
        "trending_score": 78,
        "unique_accounts": 35,
        "engagement_history": {
            "24h_ago": 0.12,
            "12h_ago": 0.28,
            "6h_ago": 0.42, 
            "1h_ago": 0.55,
            "current": 0.58
        }
    },
    "price_history": [
        {"timestamp": "2025-05-16T19:00:00", "price": 0.0000326},
        {"timestamp": "2025-05-17T07:00:00", "price": 0.0000355},
        {"timestamp": "2025-05-17T19:00:00", "price": 0.0000389},
        {"timestamp": "2025-05-18T07:00:00", "price": 0.0000412},
        {"timestamp": "2025-05-18T19:00:00", "price": 0.0000432}
    ]
}

async def test_pipeline_with_woolly():
    """Test the pipeline with the Woolly token"""
    logger.info("Initializing pipeline for Woolly token test")
    
    # Create pipeline
    pipeline = UltimatePipeline()
    
    # Initialize pipeline components
    await pipeline.initialize()
    
    logger.info("Pipeline initialized, starting Woolly token test")
    
    try:
        # Process directly through each stage to isolate the test
        # 1. Security verification
        security_results = await pipeline.security_verifier.verify_tokens([WOOLLY_TOKEN])
        passed_security = security_results.get("passed", [])
        
        if not passed_security:
            logger.error("Woolly token failed security verification, test aborted")
            return
        
        logger.info("Woolly token passed security verification")
        secured_token = passed_security[0]
        
        # 2. Social verification
        social_results = await pipeline.social_verifier.verify_tokens([secured_token])
        passed_social = social_results.get("passed", [])
        
        if not passed_social:
            logger.error("Woolly token failed social verification, test aborted")
            return
        
        logger.info("Woolly token passed social verification")
        social_token = passed_social[0]
        
        # 3. Decision stage
        decision_results = await pipeline.decision_engine.process_tokens([social_token])
        passed_decision = decision_results.get("passed", [])
        rejected_decision = decision_results.get("rejected", [])
        
        if passed_decision:
            token_with_decision = passed_decision[0]
            logger.info(f"Woolly token PASSED decision stage with score: {token_with_decision.get('decision', {}).get('decision_score', 0)}")
            logger.info(f"Decision details: {json.dumps(token_with_decision.get('decision', {}), indent=2)}")
            
            # 4. Signal generation
            signals = await pipeline.signal_generator.generate_signals([token_with_decision])
            logger.info(f"Generated signals: {json.dumps(signals, indent=2)}")
            
            # 5. Dispatch signals
            if signals:
                await pipeline.signal_dispatcher.dispatch_signals(signals)
                logger.info("Signals dispatched to Telegram")
            else:
                logger.info("No signals generated for Woolly token")
        elif rejected_decision:
            token_with_decision = rejected_decision[0]
            logger.info(f"Woolly token REJECTED by decision stage with score: {token_with_decision.get('decision', {}).get('decision_score', 0)}")
            logger.info(f"Rejection reason: {token_with_decision.get('decision', {}).get('reason', 'Unknown')}")
        else:
            logger.error("No decision was made for Woolly token")
        
    except Exception as e:
        logger.error(f"Error during Woolly token pipeline test: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        # Close pipeline components
        await pipeline.close()

if __name__ == "__main__":
    asyncio.run(test_pipeline_with_woolly())