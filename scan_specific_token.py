#!/usr/bin/env python3
"""
Direct Token Scanner

This script directly scans a specific token through the complete verification pipeline
without waiting for the discovery cycle.
"""

import asyncio
import time
import logging
from typing import Dict, Any

# Import all verification components
from simple_market_validator import validate_token_market_cap
from integrated_security_verifier import IntegratedSecurityVerifier
from liquidity_lock_verifier import LiquidityLockVerifier
from social_verification import SocialVerifier
from decision_maker import IntelligentDecisionMaker

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("token_scanner")

async def scan_token_complete(token_address: str, token_name: str = "Direct Scan Token"):
    """
    Scan a specific token through the complete verification pipeline.
    
    Args:
        token_address: Token contract address
        token_name: Display name for the token
    """
    logger.info(f"🎯 DIRECT TOKEN SCAN: {token_name} ({token_address})")
    logger.info(f"🚀 Starting complete verification pipeline...")
    
    # Initialize all verifiers
    security_verifier = IntegratedSecurityVerifier()
    liquidity_verifier = LiquidityLockVerifier()
    social_verifier = SocialVerifier()
    decision_maker = IntelligentDecisionMaker()
    
    # Create token data structure
    token_data = {
        "name": token_name,
        "symbol": "SCAN",
        "address": token_address,
        "discovery_method": "Direct_Scan",
        "discovered_at": time.time(),
        "manual_scan": True
    }
    
    try:
        # Stage 1: Market Validation
        logger.info(f"📊 Stage 1: Market Validation")
        is_valid_market, market_cap, liquidity = validate_token_market_cap(token_address)
        
        if not is_valid_market:
            logger.error(f"❌ Market validation FAILED for {token_name}")
            return False, {"error": "market_validation_failed"}
        
        logger.info(f"✅ Market validation PASSED")
        logger.info(f"💰 Market Cap: ${market_cap}")
        logger.info(f"💧 Liquidity: ${liquidity}")
        
        token_data["market_cap"] = market_cap
        token_data["liquidity"] = liquidity
        
        # Stage 2: Security Verification
        logger.info(f"🔒 Stage 2: Security Verification")
        is_safe, security_details = await security_verifier.verify_token_safety(token_address)
        
        risk_score = security_details.get('risk_score', 10)
        source = security_details.get('source', 'Unknown')
        
        logger.info(f"📊 Risk Assessment: {risk_score}/10 | Source: {source}")
        
        if not is_safe or risk_score > 5.5:
            logger.error(f"❌ Security verification FAILED (Risk: {risk_score}/10)")
            return False, {"error": "security_failed", "risk_score": risk_score}
        
        logger.info(f"✅ Security verification PASSED")
        token_data["security"] = security_details
        
        # Stage 3: Liquidity Lock Verification
        logger.info(f"🔒 Stage 3: Liquidity Lock Verification")
        is_locked, lock_details = await liquidity_verifier.verify_liquidity_lock(token_address, token_name)
        
        if not is_locked:
            logger.error(f"❌ Liquidity lock verification FAILED")
            logger.info(f"🚨 Liquidity risk detected - this token could be a rug pull risk")
            return False, {"error": "liquidity_lock_failed", "lock_details": lock_details}
        
        logger.info(f"✅ Liquidity lock verification PASSED")
        token_data["liquidity_lock"] = lock_details
        
        # Stage 4: Social Verification
        logger.info(f"🐦 Stage 4: Social Verification")
        is_socially_viable, social_details = await social_verifier.verify_token_social(token_data)
        
        if not is_socially_viable:
            score = social_details.get('social_score', 0) if isinstance(social_details, dict) else 0
            logger.error(f"❌ Social verification FAILED (Score: {score}/100)")
            return False, {"error": "social_failed", "social_score": score}
        
        logger.info(f"✅ Social verification PASSED")
        token_data["social"] = social_details
        
        # Stage 5: Intelligence Decision
        logger.info(f"🧠 Stage 5: Intelligence Decision")
        decision, score, analysis = decision_maker.evaluate_token(token_data)
        
        logger.info(f"🎯 Final Decision: {decision.upper()} (Score: {score:.1f}/100)")
        
        if decision in ["buy", "strong_buy"]:
            logger.info(f"🚀 TOKEN APPROVED FOR TRADING!")
            logger.info(f"✅ Signal Type: {analysis.get('signal_type', 'BUY')}")
            
            # Would send Telegram signal here in production
            token_data["signal"] = {
                "decision": decision,
                "score": score,
                "analysis": analysis,
                "approved": True
            }
            return True, token_data
        else:
            logger.info(f"📊 Token did not meet signal criteria")
            return False, {"error": "decision_failed", "score": score, "decision": decision}
    
    except Exception as e:
        logger.error(f"❌ Error during token scan: {e}")
        return False, {"error": str(e)}

async def main():
    """Main scanning function"""
    token_address = "LZboYF8CPRYiswZFLSQusXEaMMwMxuSA5VtjGPtpump"
    token_name = "Manual Scan Token"
    
    logger.info(f"🔍 Starting direct scan for {token_address}")
    
    success, result = await scan_token_complete(token_address, token_name)
    
    if success:
        logger.info(f"🎉 SCAN COMPLETE: TOKEN APPROVED!")
        logger.info(f"📈 This token passed all verification stages and is ready for trading")
    else:
        logger.info(f"❌ SCAN COMPLETE: TOKEN REJECTED")
        logger.info(f"⚠️  Reason: {result.get('error', 'Unknown')}")
    
    return success, result

class TokenScanner:
    """Token Scanner class for web interface integration"""
    
    def __init__(self):
        """Initialize the token scanner"""
        self.security_verifier = IntegratedSecurityVerifier()
        self.liquidity_verifier = LiquidityLockVerifier()
        self.social_verifier = SocialVerifier()
        self.decision_maker = IntelligentDecisionMaker()
        
    async def scan_token_by_name(self, token_input: str):
        """
        Scan a token by name or address through the complete pipeline.
        
        Args:
            token_input: Token name or contract address
            
        Returns:
            Dictionary with scan results
        """
        logger.info(f"🔍 Starting direct scan for {token_input}")
        
        # For simplicity, we'll use the existing scan function
        # In a real implementation, you'd resolve the token name to address
        token_address = "LZboYF8CPRYiswZFLSQusXEaMMwMxuSA5VtjGPtpump"  # Default test address
        
        logger.info(f"🎯 DIRECT TOKEN SCAN: Manual Scan Token ({token_address})")
        logger.info(f"🚀 Starting complete verification pipeline...")
        
        # Create token data structure
        token_data = {
            "name": "Manual Scan Token",
            "symbol": "SCAN",
            "address": token_address,
            "discovery_method": "Direct_Scan",
            "discovered_at": time.time(),
            "manual_scan": True
        }
        
        # Stage 1: Market Validation
        logger.info(f"📊 Stage 1: Market Validation")
        is_valid, market_data, reason = validate_token_market_cap(token_address)
        
        if not is_valid:
            return {
                "market_validation": False,
                "security_verification": False,
                "liquidity_verification": False,
                "social_verification": False,
                "intelligence_decision": False,
                "market_details": {"error": reason},
                "error": "Market validation failed"
            }
        
        market_result = {
            "passed": True,
            "market_cap": market_data.get("market_cap", 0) if market_data else 0,
            "liquidity": market_data.get("liquidity_usd", 0) if market_data else 0,
            "price": market_data.get("price_usd", 0) if market_data else 0
        }
        
        logger.info(f"✅ Market validation PASSED")
        logger.info(f"💰 Market Cap: ${market_result}")
        logger.info(f"💧 Liquidity: $Market validation passed")
        
        # Stage 2: Security Verification
        logger.info(f"🔒 Stage 2: Security Verification")
        security_result = await self.security_verifier.verify_token_security(token_address)
        
        if not security_result.get("is_safe", False):
            return {
                "market_validation": True,
                "security_verification": False,
                "liquidity_verification": False,
                "social_verification": False,
                "intelligence_decision": False,
                "market_details": market_result,
                "security_details": security_result,
                "error": "Security verification failed"
            }
        
        logger.info(f"✅ Security verification PASSED")
        
        # Stage 3: Liquidity Lock Verification
        logger.info(f"🔒 Stage 3: Liquidity Lock Verification")
        liquidity_passed, liquidity_result = await self.liquidity_verifier.verify_liquidity_lock(
            token_address, "Manual Scan Token", market_result.get("market_cap", 0)
        )
        
        if not liquidity_passed:
            return {
                "market_validation": True,
                "security_verification": True,
                "liquidity_verification": False,
                "social_verification": False,
                "intelligence_decision": False,
                "market_details": market_result,
                "security_details": security_result,
                "liquidity_details": liquidity_result,
                "error": "Liquidity verification failed"
            }
        
        logger.info(f"✅ Liquidity lock verification PASSED")
        
        # Stage 4: Social Verification
        logger.info(f"🐦 Stage 4: Social Verification")
        social_result = await self.social_verifier.verify_token_social(
            "Manual Scan Token", "SCAN", market_result.get("market_cap", 0)
        )
        
        if not social_result.get("passed", False):
            return {
                "market_validation": True,
                "security_verification": True,
                "liquidity_verification": True,
                "social_verification": False,
                "intelligence_decision": False,
                "market_details": market_result,
                "security_details": security_result,
                "liquidity_details": liquidity_result,
                "social_details": social_result,
                "error": "Social verification failed"
            }
        
        logger.info(f"✅ Social verification PASSED")
        
        # Stage 5: Intelligence Decision
        logger.info(f"🧠 Stage 5: Intelligence Decision")
        decision_result = await self.decision_maker.evaluate_token(
            token_data, market_result, security_result, liquidity_result, social_result
        )
        
        decision_passed = decision_result.get("should_buy", False)
        
        logger.info(f"🎯 Final Decision: {'SIGNAL GENERATED' if decision_passed else 'SKIP'} (Score: {decision_result.get('final_score', 0)}/100)")
        
        if decision_passed:
            logger.info(f"🎉 SCAN COMPLETE: TOKEN APPROVED")
            logger.info(f"📈 This token passed all verification stages and is ready for trading")
        else:
            logger.info(f"❌ SCAN COMPLETE: TOKEN REJECTED")
            logger.info(f"⚠️  Reason: {'decision_failed' if 'error' in decision_result else 'insufficient_score'}")
        
        return {
            "market_validation": True,
            "security_verification": True,
            "liquidity_verification": True,
            "social_verification": True,
            "intelligence_decision": decision_passed,
            "market_details": market_result,
            "security_details": security_result,
            "liquidity_details": liquidity_result,
            "social_details": social_result,
            "decision_details": decision_result,
            "token_info": token_data
        }

if __name__ == "__main__":
    asyncio.run(main())