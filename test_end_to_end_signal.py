#!/usr/bin/env python3
"""
Test End-to-End Signal Generation

This script tests the complete pipeline from token discovery through 
to Telegram signal generation using real tokens from the discovery system.
"""

import os
import json
import logging
import asyncio
from datetime import datetime
from typing import Dict, Any

# Import pipeline components
from solana_tracker_filtered_discovery import SolanaTrackerFilteredDiscovery
from simple_market_validator import validate_token_market_cap
from integrated_security_verifier import IntegratedSecurityVerifier
from liquidity_lock_verifier import LiquidityLockVerifier
from social_verification import SocialVerifier
from decision_maker import IntelligentDecisionMaker
from telegram_signal_sender import send_telegram_message, TelegramSignalSender

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("end_to_end_test")

async def test_with_specific_token():
    """Test the pipeline with a specific token that might pass all stages"""
    
    logger.info("🧪 Starting end-to-end pipeline test with real token")
    
    # Initialize components
    discovery = SolanaTrackerFilteredDiscovery()
    security_verifier = IntegratedSecurityVerifier()
    liquidity_verifier = LiquidityLockVerifier()
    social_verifier = SocialVerifier()
    decision_maker = IntelligentDecisionMaker()
    telegram_sender = TelegramSignalSender()
    
    try:
        # Step 1: Get recent tokens from discovery
        logger.info("🔍 Getting recent tokens from Solana Tracker...")
        discovered_tokens = discovery.discover_tokens()
        
        if not discovered_tokens:
            logger.warning("No tokens discovered, cannot test pipeline")
            return False
        
        # Pick the first token for testing
        test_token = discovered_tokens[0]
        logger.info(f"📝 Testing with token: {test_token.get('name', 'Unknown')} ({test_token.get('symbol', '???')})")
        
        # Step 2: Market validation
        logger.info("💰 Validating market cap...")
        market_valid = validate_token_market_cap(test_token)
        if not market_valid:
            logger.info("❌ Token failed market validation - this is normal for testing")
            # Continue anyway for testing purposes
        
        # Step 3: Security verification
        logger.info("🔒 Running security verification...")
        try:
            security_passed, security_data = await security_verifier.verify_token(
                test_token.get("address", ""),
                test_token
            )
            
            if security_data:
                test_token.update(security_data)
                logger.info(f"✅ Security check completed - Passed: {security_passed}")
        except Exception as e:
            logger.warning(f"Security verification error: {e}")
        
        # Step 4: Liquidity verification
        logger.info("💧 Checking liquidity lock...")
        try:
            liquidity_passed, liquidity_data = await liquidity_verifier.verify_liquidity_lock(
                test_token.get("address", ""),
                test_token
            )
            
            if liquidity_data:
                test_token.update(liquidity_data)
                logger.info(f"✅ Liquidity check completed - Passed: {liquidity_passed}")
        except Exception as e:
            logger.warning(f"Liquidity verification error: {e}")
        
        # Step 5: Social verification  
        logger.info("🐦 Running social verification...")
        social_result = await social_verifier.verify_token_social(test_token)
        
        if social_result:
            test_token.update(social_result)
            logger.info(f"✅ Social check completed - Score: {social_result.get('social_score', 'N/A')}")
        
        # Step 6: Decision making
        logger.info("🎯 Making investment decision...")
        decision, score, analysis = decision_maker.evaluate_token(test_token)
        
        test_token.update({
            "decision": decision,
            "decision_score": score,
            "signal_type": analysis.get("signal_type", "BUY"),
            "prediction": analysis.get("prediction", {}),
            "timestamp": datetime.now().timestamp()
        })
        
        logger.info(f"🎯 Decision: {decision} (Score: {score:.1f})")
        
        # Step 7: Send signal regardless of decision (for testing)
        logger.info("📱 Formatting and sending test signal...")
        
        # Format the signal message
        message = telegram_sender.format_signal_message(test_token)
        
        # Add test prefix to message
        test_message = f"🧪 <b>PIPELINE TEST</b> 🧪\n\n{message}\n\n<i>This is an end-to-end test of the signal system.</i>"
        
        # Send to Telegram
        success = send_telegram_message(test_message)
        
        if success:
            logger.info("✅ Test signal sent successfully to Telegram!")
            logger.info(f"📊 Pipeline test completed with token: {test_token.get('name', 'Unknown')}")
            return True
        else:
            logger.error("❌ Failed to send test signal")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error during pipeline test: {e}")
        return False

async def main():
    """Main test function"""
    logger.info("🚀 Starting end-to-end pipeline test")
    
    success = await test_with_specific_token()
    
    if success:
        print("\n✅ End-to-end test completed successfully!")
        print("Check your Telegram channel for the test signal.")
    else:
        print("\n❌ End-to-end test failed.")
        print("Check the logs above for details.")

if __name__ == "__main__":
    asyncio.run(main())