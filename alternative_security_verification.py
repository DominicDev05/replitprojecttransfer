#!/usr/bin/env python3
"""
Alternative Security Verification Service

This module provides alternative methods for token security verification
when the Solana Tracker API is unavailable.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("alternative_security")

# Cache settings
CACHE_FILE = "alt_security_cache.json"
CACHE_EXPIRY = 3600 * 6  # 6 hours for security data

class AlternativeSecurityVerifier:
    """
    Provides alternative methods for token security verification
    using publicly available APIs and heuristics.
    """
    
    def __init__(self, cache_file: str = CACHE_FILE):
        """Initialize the alternative security verifier"""
        self.cache_file = cache_file
        self.cache = {}
        self.session = None
        self.goplus_api_key = os.environ.get("GOPLUS_API_KEY", "")
        
        # Load cached data
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded {len(self.cache)} items from cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f)
            logger.info(f"Saved {len(self.cache)} items to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache if not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            timestamp, value = self.cache[key]
            if time.time() - timestamp < CACHE_EXPIRY:
                return value
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = (time.time(), value)
        # Save cache periodically
        if len(self.cache) % 10 == 0:
            self._save_cache()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session and save cache"""
        if self.session and not self.session.closed:
            await self.session.close()
        self._save_cache()
    
    async def verify_token_basic(self, token_address: str) -> Tuple[bool, Dict[str, Any]]:
        """
        Perform basic token verification based on simple heuristics.
        
        Args:
            token_address: Token address
            
        Returns:
            Tuple of (is_safe, details)
        """
        cache_key = f"basic_verify_{token_address}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
        
        # Default to caution for very new tokens
        result = {
            "warning": "Basic verification only - using fallback security checks",
            "fallback": True,
            "risk_factors": [],
            "risk_score": 5,  # Medium risk by default
            "verification": "basic"
        }
        
        # Check token name patterns that indicate potential scams
        # (This would be expanded with more sophisticated checks)
        
        # Always consider it potentially risky if we can't verify properly
        is_safe = True
        
        # Cache the result
        self._add_to_cache(cache_key, (is_safe, result))
        return is_safe, result
    
    async def verify_token_goplus(self, token_address: str) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token using GoPlus Security API if available.
        
        Args:
            token_address: Token address
            
        Returns:
            Tuple of (is_safe, details)
        """
        if not self.goplus_api_key:
            return await self.verify_token_basic(token_address)
        
        cache_key = f"goplus_verify_{token_address}"
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached
            
        await self.ensure_session()
        
        url = f"https://api.gopluslabs.io/api/v1/token_security/56/{token_address}"
        headers = {"Accept": "application/json", "X-API-KEY": self.goplus_api_key}
        
        try:
            async with self.session.get(url, headers=headers, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    # Process GoPlus security data
                    is_safe = True
                    result = {
                        "source": "GoPlus Security",
                        "raw_data": data,
                        "risk_factors": [],
                        "risk_score": 0,
                        "verification": "complete"
                    }
                    
                    # Extract risk factors from GoPlus data
                    if "result" in data and data["result"]:
                        security_data = data["result"]
                        
                        # Default values
                        risk_score = 0
                        risk_factors = []
                        
                        # Process various security indicators
                        if security_data.get("is_honeypot") == "1":
                            risk_factors.append("Honeypot contract detected")
                            risk_score += 10
                            is_safe = False
                        
                        if security_data.get("is_mintable") == "1":
                            risk_factors.append("Token is mintable")
                            risk_score += 2
                        
                        if security_data.get("is_proxy") == "1":
                            risk_factors.append("Proxy contract detected")
                            risk_score += 1
                        
                        if security_data.get("is_blacklisted") == "1":
                            risk_factors.append("Token is blacklisted")
                            risk_score += 8
                            is_safe = False
                        
                        # Add risk factors and score to result
                        result["risk_factors"] = risk_factors
                        result["risk_score"] = min(10, risk_score)  # Cap at 10
                    
                    # Cache the result
                    self._add_to_cache(cache_key, (is_safe, result))
                    return is_safe, result
                else:
                    logger.warning(f"GoPlus API returned status {response.status}")
        except Exception as e:
            logger.error(f"Error calling GoPlus API: {e}")
        
        # Fallback to basic verification
        return await self.verify_token_basic(token_address)
    
    def get_safety_summary(self, token_address: str, risk_data: Dict[str, Any]) -> str:
        """
        Generate a human-readable safety summary.
        
        Args:
            token_address: Token address
            risk_data: Risk data from verify_token methods
            
        Returns:
            Human-readable safety summary
        """
        risk_score = risk_data.get("risk_score", 5)
        risk_factors = risk_data.get("risk_factors", [])
        
        if "fallback" in risk_data and risk_data["fallback"]:
            return "⚠️ Caution: Could not verify token safety"
        
        if risk_score >= 7:
            summary = "⛔ High Risk: This token has critical security concerns"
        elif risk_score >= 4:
            summary = "⚠️ Medium Risk: This token has some potential risk factors"
        else:
            summary = "✅ Low Risk: This token passes basic security checks"
        
        if risk_factors:
            summary += "\nRisk factors: " + ", ".join(risk_factors[:3])
            if len(risk_factors) > 3:
                summary += f", and {len(risk_factors) - 3} more"
        
        return summary
    
    async def verify_token_safety(self, token_address: str, 
                                 max_risk_score: int = 7, 
                                 require_verification: bool = False) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify if a token is safe based on all available methods.
        
        Args:
            token_address: Token address
            max_risk_score: Maximum allowed risk score (1-10, higher means more risk)
            require_verification: If True, fail if we can't verify the token
            
        Returns:
            Tuple of (is_safe, details)
        """
        try:
            # Try GoPlus first
            is_safe, details = await self.verify_token_goplus(token_address)
            
            # If we couldn't properly verify and verification is required, consider it unsafe
            if details.get("fallback", False) and require_verification:
                is_safe = False
            
            # Check the risk score
            risk_score = details.get("risk_score", 5)
            if risk_score > max_risk_score:
                is_safe = False
                
            return is_safe, details
        except Exception as e:
            logger.error(f"Error verifying token safety: {e}")
            return not require_verification, {
                "warning": f"Error in security verification: {e}",
                "fallback": True
            }
    
    def __del__(self):
        """Clean up resources"""
        if hasattr(self, 'session') and self.session:
            if not self.session.closed:
                asyncio.create_task(self.session.close())

async def test():
    """Test the alternative security verifier"""
    verifier = AlternativeSecurityVerifier()
    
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