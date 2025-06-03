#!/usr/bin/env python3
"""
Integrated Security Verification System

This module provides a unified interface for token security verification
that uses AlphaMemeAnalyzer as the primary method with fallbacks.
"""

import os
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple

# Import our custom Solana token security system
from solana_token_security import TokenSecurityVerifier

# Try to import legacy security verification methods
try:
    from resilient_solana_tracker import ResilientSolanaTrackerClient
    HAS_SOLANA_TRACKER = True
except ImportError:
    HAS_SOLANA_TRACKER = False

try:
    from adaptive_goplus_client import AdaptiveGoPlusClient
    HAS_GOPLUS = True
except ImportError:
    HAS_GOPLUS = False

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("integrated_security")

class IntegratedSecurityVerifier:
    """
    Integrated security verifier that uses AlphaMemeAnalyzer as the primary
    method with fallbacks to other services.
    """
    
    def __init__(self):
        """Initialize the integrated security verifier"""
        # Primary security verifier (AlphaMemeAnalyzer)
        try:
            self.primary_verifier = TokenSecurityVerifier()
            logger.info("Initialized AlphaMemeAnalyzer as primary security method")
        except Exception as e:
            logger.error(f"Failed to initialize AlphaMemeAnalyzer: {e}")
            # Try fallback to Solana Tracker if available
            try:
                from real_solana_tracker_security import RealSolanaTrackerSecurity
                self.primary_verifier = RealSolanaTrackerSecurity()
                logger.info("Fallback to Solana Tracker Risk API")
            except Exception as e2:
                logger.error(f"All security verifiers failed: {e2}")
                self.primary_verifier = None
        
        # Fallback verifiers
        self.solana_tracker = None
        self.goplus = None
        
        # Initialize fallback verifiers if available
        if HAS_SOLANA_TRACKER:
            try:
                self.solana_tracker = ResilientSolanaTrackerClient()
                logger.info("Initialized Solana Tracker client as fallback")
            except Exception as e:
                logger.warning(f"Could not initialize Solana Tracker client: {e}")
        
        if HAS_GOPLUS:
            try:
                self.goplus = AdaptiveGoPlusClient()
                logger.info("Initialized GoPlus client as fallback")
            except Exception as e:
                logger.warning(f"Could not initialize GoPlus client: {e}")
    
    async def verify_token_safety(self, token_address: str, 
                                  max_risk_score: float = 7.0, 
                                  require_verification: bool = False) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token safety using all available methods, prioritizing AlphaMemeAnalyzer.
        
        Args:
            token_address: Token address
            max_risk_score: Maximum allowed risk score (0-10, higher means more risk)
            require_verification: If True, fail if contract not verified
            
        Returns:
            Tuple of (is_safe, details)
        """
        # Try AlphaMemeAnalyzer primary method first
        try:
            is_safe, details = await self.primary_verifier.verify_token_safety(
                token_address=token_address,
                max_risk_score=max_risk_score
            )
            logger.info(f"Successfully verified {token_address} using AlphaMemeAnalyzer")
            return is_safe, details
        except Exception as e:
            logger.warning(f"AlphaMemeAnalyzer verification failed for {token_address}: {e}")
        
        # Try Solana Tracker as first fallback
        if self.solana_tracker:
            try:
                is_safe, details = await self.solana_tracker.verify_token_safety(
                    token_address=token_address,
                    max_risk_score=max_risk_score,
                    require_verification=require_verification
                )
                
                # Standardize response format
                if not isinstance(details, dict):
                    details = {"solana_tracker_result": details}
                
                details["source"] = "Solana Tracker (fallback)"
                details["risk_score"] = details.get("risk_score", 5.0)
                details["risk_factors"] = details.get("risk_factors", [])
                
                logger.info(f"Successfully verified {token_address} using Solana Tracker fallback")
                return is_safe, details
            except Exception as e:
                logger.warning(f"Solana Tracker verification failed for {token_address}: {e}")
        
        # Try GoPlus as second fallback
        if self.goplus:
            try:
                is_safe, details = await self.goplus.verify_token_safety(
                    token_address=token_address,
                    min_score=100 - (max_risk_score * 10)  # Convert to GoPlus scale
                )
                
                # Standardize response format
                normalized_details = {
                    "source": "GoPlus (fallback)",
                    "risk_score": 10 - (details.get("security_score", 50) / 10),  # Convert to 0-10 scale
                    "risk_factors": details.get("risk_factors", []),
                    "raw_data": details
                }
                
                logger.info(f"Successfully verified {token_address} using GoPlus fallback")
                return is_safe, normalized_details
            except Exception as e:
                logger.warning(f"GoPlus verification failed for {token_address}: {e}")
        
        # Last resort: basic verification
        logger.warning(f"All verification methods failed for {token_address}, using basic verification")
        return self._basic_verification(token_address, require_verification)
    
    def _basic_verification(self, token_address: str, require_verification: bool) -> Tuple[bool, Dict[str, Any]]:
        """
        Perform basic verification when all methods fail.
        
        Args:
            token_address: Token address
            require_verification: If True, fail if we can't verify
            
        Returns:
            Tuple of (is_safe, details)
        """
        is_safe = not require_verification
        details = {
            "source": "Basic verification (fallback)",
            "risk_score": 8.0,  # High risk due to inability to verify
            "risk_factors": ["Could not verify token security"],
            "warning": "Token security could not be verified"
        }
        
        return is_safe, details
    
    def get_safety_summary(self, token_address: str, risk_data: Dict[str, Any]) -> str:
        """
        Generate a human-readable safety summary.
        
        Args:
            token_address: Token address
            risk_data: Risk data from verify_token_safety
            
        Returns:
            Human-readable safety summary
        """
        source = risk_data.get("source", "Unknown")
        
        # Use the appropriate formatter based on source
        if source.startswith("AlphaMemeAnalyzer") and hasattr(self.primary_verifier, "get_safety_summary"):
            return self.primary_verifier.get_safety_summary(token_address, risk_data)
        elif source.startswith("Solana Tracker") and self.solana_tracker:
            return self.solana_tracker.get_safety_summary(token_address, risk_data)
        elif source.startswith("GoPlus") and self.goplus:
            # Format GoPlus summary
            risk_score = risk_data.get("risk_score", 5.0)
            risk_factors = risk_data.get("risk_factors", [])
            
            if risk_score >= 7.0:
                summary = f"⛔ HIGH RISK: Token {token_address} has critical security concerns (GoPlus)"
            elif risk_score >= 4.0:
                summary = f"⚠️ MEDIUM RISK: Token {token_address} has potential security issues (GoPlus)"
            else:
                summary = f"✅ LOW RISK: Token {token_address} passes security verification (GoPlus)"
            
            if risk_factors:
                summary += "\n🚩 Risk factors: " + ", ".join(risk_factors[:3])
                
            return summary
        else:
            # Generic formatter for other sources
            risk_score = risk_data.get("risk_score", 5.0)
            risk_factors = risk_data.get("risk_factors", [])
            warning = risk_data.get("warning", "")
            
            if warning:
                summary = f"⚠️ WARNING: {warning}"
            elif risk_score >= 7.0:
                summary = f"⛔ HIGH RISK: Token {token_address} has critical security concerns"
            elif risk_score >= 4.0:
                summary = f"⚠️ MEDIUM RISK: Token {token_address} has potential security issues"
            else:
                summary = f"✅ LOW RISK: Token {token_address} passes security verification"
            
            if risk_factors:
                summary += "\n🚩 Risk factors: " + ", ".join(risk_factors[:3])
                
            summary += f"\n🛡️ Verified by: {source}"
            
            return summary

async def test():
    """Test the integrated security verifier"""
    verifier = IntegratedSecurityVerifier()
    
    # Test with some example tokens
    test_tokens = [
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC (known good)
        "So11111111111111111111111111111111111111112",   # wSOL (known good)
        "7Qg1LbxAVxzq91ufMB68Gt3LPTBKyBR9rMW5hCWc43Sp"  # Random token
    ]
    
    for token in test_tokens:
        is_safe, details = await verifier.verify_token_safety(token)
        print(f"Safety verdict for {token}: {is_safe}")
        print(f"Risk score: {details.get('risk_score', 'N/A')}")
        print(f"Source: {details.get('source', 'Unknown')}")
        print(verifier.get_safety_summary(token, details))
        print("-" * 50)

if __name__ == "__main__":
    asyncio.run(test())