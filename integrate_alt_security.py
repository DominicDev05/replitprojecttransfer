#!/usr/bin/env python3
"""
Security Verification Integration Module

This module provides a unified interface for token security verification
that tries multiple security verification services and falls back gracefully.
"""

import os
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple

# Import the alternative security verification
from alternative_security_verification import AlternativeSecurityVerifier

# Import the Solana Tracker client (if available, but might not work)
try:
    from resilient_solana_tracker import ResilientSolanaTrackerClient
    HAS_SOLANA_TRACKER = True
except ImportError:
    HAS_SOLANA_TRACKER = False

# Import GoPlus client if available
try:
    from adaptive_goplus_client import AdaptiveGoPlusClient
    HAS_GOPLUS = True
except ImportError:
    HAS_GOPLUS = False

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("security_integration")

class IntegratedSecurityVerifier:
    """
    Integrated security verifier that uses multiple sources
    and provides fallback mechanisms.
    """
    
    def __init__(self):
        """Initialize the integrated security verifier"""
        self.alt_verifier = AlternativeSecurityVerifier()
        
        # Initialize optional clients if available
        self.solana_tracker = None
        if HAS_SOLANA_TRACKER:
            try:
                self.solana_tracker = ResilientSolanaTrackerClient()
            except Exception as e:
                logger.warning(f"Could not initialize Solana Tracker client: {e}")
        
        self.goplus = None
        if HAS_GOPLUS:
            try:
                self.goplus = AdaptiveGoPlusClient()
            except Exception as e:
                logger.warning(f"Could not initialize GoPlus client: {e}")
    
    async def verify_token_safety(self, token_address: str, 
                                  max_risk_score: int = 7, 
                                  require_verification: bool = False) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token safety using all available methods.
        
        Args:
            token_address: Token address
            max_risk_score: Maximum allowed risk score (1-10, higher means more risk)
            require_verification: If True, fail if we can't properly verify the token
            
        Returns:
            Tuple of (is_safe, details)
        """
        # Attempt verification from highest quality source first
        
        # Try Solana Tracker first (if available)
        if self.solana_tracker:
            try:
                is_safe, details = await self.solana_tracker.verify_token_safety(
                    token_address=token_address,
                    max_risk_score=max_risk_score,
                    require_verification=False  # Don't require, we have fallbacks
                )
                
                # If we got meaningful data (not fallback), return it
                if not details.get("fallback", False):
                    logger.info(f"Successfully verified {token_address} using Solana Tracker")
                    return is_safe, details
                else:
                    logger.warning(f"Solana Tracker verification failed for {token_address}, trying next source")
            except Exception as e:
                logger.warning(f"Error in Solana Tracker verification: {e}")
        
        # Try GoPlus next (if available)
        if self.goplus:
            try:
                is_safe, details = await self.goplus.verify_token_safety(
                    token_address=token_address,
                    min_score=100 - (max_risk_score * 10)  # Convert to GoPlus scale
                )
                
                # GoPlus returns tuple of (is_safe, details)
                if details:
                    logger.info(f"Successfully verified {token_address} using GoPlus")
                    # Normalize details format
                    normalized_details = {
                        "source": "GoPlus",
                        "risk_score": 10 - (details.get("security_score", 50) / 10),
                        "risk_factors": details.get("risk_factors", []),
                        "raw_data": details,
                        "verification": "complete"
                    }
                    return is_safe, normalized_details
                else:
                    logger.warning(f"GoPlus verification failed for {token_address}, trying next source")
            except Exception as e:
                logger.warning(f"Error in GoPlus verification: {e}")
        
        # Finally, fall back to alternative verification
        try:
            is_safe, details = await self.alt_verifier.verify_token_safety(
                token_address=token_address,
                max_risk_score=max_risk_score,
                require_verification=require_verification
            )
            logger.info(f"Verified {token_address} using alternative security verifier")
            return is_safe, details
        except Exception as e:
            logger.error(f"Error in alternative verification: {e}")
            # If all verification methods fail, return a safe default based on require_verification
            return not require_verification, {
                "warning": "All security verification methods failed",
                "fallback": True,
                "risk_factors": ["Verification failure"],
                "verification": "failed"
            }
    
    def get_safety_summary(self, token_address: str, risk_data: Dict[str, Any]) -> str:
        """
        Generate a human-readable safety summary.
        
        Args:
            token_address: Token address
            risk_data: Risk data from verify_token methods
            
        Returns:
            Human-readable safety summary
        """
        source = risk_data.get("source", "Unknown")
        
        # Try to use the source-specific formatter if available
        if source == "Solana Tracker" and self.solana_tracker:
            return self.solana_tracker.get_safety_summary(token_address, risk_data)
        elif source == "GoPlus" and self.goplus:
            # GoPlus-specific formatting if needed
            pass
        
        # Default to the alternative verifier's formatter
        return self.alt_verifier.get_safety_summary(token_address, risk_data)
    
    async def close(self):
        """Close all clients"""
        closing_tasks = []
        
        if self.solana_tracker:
            closing_tasks.append(self.solana_tracker.close())
        
        if self.goplus:
            closing_tasks.append(self.goplus.close())
        
        closing_tasks.append(self.alt_verifier.close())
        
        await asyncio.gather(*closing_tasks)

async def test():
    """Test the integrated security verifier"""
    verifier = IntegratedSecurityVerifier()
    
    # Test with USDC token
    token_address = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    is_safe, details = await verifier.verify_token_safety(token_address)
    print(f"Safety verdict for {token_address}: {is_safe}")
    print(f"Safety details: {details}")
    print(f"Safety summary: {verifier.get_safety_summary(token_address, details)}")
    print("=" * 50)
    
    # Test with mSOL token
    token_address = "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So"
    is_safe, details = await verifier.verify_token_safety(token_address)
    print(f"Safety verdict for {token_address}: {is_safe}")
    print(f"Safety details: {details}")
    print(f"Safety summary: {verifier.get_safety_summary(token_address, details)}")
    
    await verifier.close()

if __name__ == "__main__":
    asyncio.run(test())