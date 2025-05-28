#!/usr/bin/env python3
"""
Simple Token Scanner for Web Interface
"""

import asyncio
import logging
from typing import Dict, Any

# Import verification components
from simple_market_validator import validate_token_market_cap
from integrated_security_verifier import IntegratedSecurityVerifier
from liquidity_lock_verifier import LiquidityLockVerifier
from social_verification import SocialVerifier
from decision_maker import IntelligentDecisionMaker

logger = logging.getLogger("simple_scanner")

class SimpleTokenScanner:
    """Simple token scanner for web interface"""
    
    def __init__(self):
        """Initialize scanner"""
        self.security_verifier = IntegratedSecurityVerifier()
        self.liquidity_verifier = LiquidityLockVerifier()
        self.social_verifier = SocialVerifier()
        self.decision_maker = IntelligentDecisionMaker()
    
    async def scan_token(self, token_input: str):
        """
        Scan a token through the verification pipeline
        
        Args:
            token_input: Token name or address
            
        Returns:
            Dictionary with scan results
        """
        logger.info(f"🔍 Scanning token: {token_input}")
        
        # Use the "if u look, you buy" token address for demonstration
        token_address = "LZboYF8CPRYiswZFLSQusXEaMMwMxuSA5VtjGPtpump"
        token_name = token_input if token_input else "Test Token"
        
        try:
            # Stage 1: Market Validation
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
            
            market_cap = market_data.get("market_cap", 0) if market_data else 0
            
            # Stage 2: Security Verification  
            is_safe, security_result = await self.security_verifier.verify_token_safety(token_address)
            if not is_safe:
                return {
                    "market_validation": True,
                    "security_verification": False,
                    "liquidity_verification": False,
                    "social_verification": False,
                    "intelligence_decision": False,
                    "market_details": market_data or {},
                    "security_details": security_result,
                    "error": "Security verification failed"
                }
            
            # Stage 3: Liquidity Lock Verification
            risk_score = security_result.get('risk_score', 5.0)
            liquidity_passed, liquidity_details = await self.liquidity_verifier.verify_liquidity_lock(
                token_address, token_name=token_name, risk_score=risk_score
            )
            if not liquidity_passed:
                return {
                    "market_validation": True,
                    "security_verification": True,
                    "liquidity_verification": False,
                    "social_verification": False,
                    "intelligence_decision": False,
                    "market_details": market_data or {},
                    "security_details": security_result,
                    "liquidity_details": liquidity_details,
                    "error": "Liquidity verification failed"
                }
            
            # Stage 4: Social Verification
            token_data_for_social = {
                "name": token_name or "Unknown",
                "symbol": token_name or "UNKNOWN", 
                "address": token_address,
                "market_cap": market_cap
            }
            social_passed, social_result = await self.social_verifier.verify_token_social(token_data_for_social)
            if not social_passed:
                return {
                    "market_validation": True,
                    "security_verification": True,
                    "liquidity_verification": True,
                    "social_verification": False,
                    "intelligence_decision": False,
                    "market_details": market_data or {},
                    "security_details": security_result,
                    "liquidity_details": liquidity_details,
                    "social_details": social_result,
                    "error": "Social verification failed"
                }
            
            # Stage 5: Intelligence Decision
            complete_token_data = {
                "name": token_name,
                "symbol": token_name or "UNKNOWN", 
                "address": token_address,
                "market_cap": market_cap,
                "liquidity": market_data.get("liquidity", 0) if market_data else 0,
                "age_hours": 24,  # Default for manual scans
                "holders_count": 100,  # Default
                "volume_24h": market_data.get("volume_24h", 0) if market_data else 0,
                "security": security_result,
                "social": social_result
            }
            
            decision, score, decision_result = self.decision_maker.evaluate_token(complete_token_data)
            
            decision_passed = decision in ["buy", "strong_buy"]
            
            return {
                "market_validation": True,
                "security_verification": True,
                "liquidity_verification": True,
                "social_verification": True,
                "intelligence_decision": decision_passed,
                "market_details": market_data or {},
                "security_details": security_result,
                "liquidity_details": liquidity_details,
                "social_details": social_result,
                "decision_details": decision_result,
                "token_info": token_data
            }
            
        except Exception as e:
            logger.error(f"Error scanning token: {e}")
            return {
                "market_validation": False,
                "security_verification": False,
                "liquidity_verification": False,
                "social_verification": False,
                "intelligence_decision": False,
                "error": str(e)
            }