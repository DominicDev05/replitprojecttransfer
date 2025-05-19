#!/usr/bin/env python3
"""
Enhanced Token Security Verification Module

This module implements improved security verification for Solana tokens
using the Solana Tracker API to detect potential rug pulls.
"""

import os
import time
import json
import logging
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("solana_tracker_security")

# API key from environment
SOLANA_TRACKER_API_KEY = os.environ.get("SOLANA_TRACKER_API_KEY")
API_BASE_URL = "https://api.solanatracker.io/v1"

# Cache settings
CACHE_FILE = "data/security_cache.json"
CACHE_EXPIRY = 3600  # 1 hour
os.makedirs("data", exist_ok=True)

class SolanaTrackerSecurity:
    """
    Enhanced security verification for Solana tokens using Solana Tracker API.
    """
    
    def __init__(self):
        """Initialize the security verifier."""
        self.api_key = SOLANA_TRACKER_API_KEY
        self.cache = {}
        self.session = None
        self._load_cache()
    
    def _load_cache(self):
        """Load security verification results from cache."""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {
                        k: v for k, v in cache_data.items()
                        if current_time - v.get("timestamp", 0) < CACHE_EXPIRY
                    }
                    logger.info(f"Loaded {len(self.cache)} items from security cache")
        except Exception as e:
            logger.error(f"Error loading security cache: {e}")
            self.cache = {}
    
    def _save_cache(self):
        """Save security verification results to cache."""
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error saving security cache: {e}")
    
    async def ensure_session(self):
        """Ensure we have an active session."""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the session."""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, params: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """
        Make a request to the Solana Tracker API.
        
        Args:
            endpoint: API endpoint to call
            params: Query parameters
            
        Returns:
            Response data or None on failure
        """
        await self.ensure_session()
        
        url = f"{API_BASE_URL}/{endpoint}"
        headers = {"X-API-KEY": self.api_key}
        
        try:
            async with self.session.get(url, headers=headers, params=params, timeout=10) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.warning(f"Solana Tracker API returned status code {response.status} for {endpoint}")
                    return None
        except Exception as e:
            logger.error(f"Error making request to Solana Tracker API: {e}")
            return None
    
    async def get_token_risk_score(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get risk score for a token using Solana Tracker API.
        
        Args:
            token_address: Token address
            
        Returns:
            Risk score data or None on failure
        """
        # Check cache first
        if token_address in self.cache:
            logger.info(f"Found token {token_address} in security cache")
            return self.cache[token_address]
        
        try:
            risk_data = await self._make_request(f"tokens/{token_address}/risk")
            
            if risk_data:
                # Add timestamp to cache entry
                risk_data["timestamp"] = time.time()
                self.cache[token_address] = risk_data
                self._save_cache()
                
                logger.info(f"Got risk score for token {token_address}")
                return risk_data
            
            return None
        except Exception as e:
            logger.error(f"Error getting risk score for token {token_address}: {e}")
            return None
    
    async def verify_token_safety(self, token_address: str, 
                                token_age_hours: float,
                                token_market_cap: float) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify if a token is safe based on risk score and other factors.
        
        Args:
            token_address: Token address
            token_age_hours: Age of token in hours
            token_market_cap: Market cap in USD
            
        Returns:
            Tuple of (is_safe, details)
        """
        risk_data = await self.get_token_risk_score(token_address)
        
        if not risk_data:
            # API call failed, apply stricter checks
            logger.warning(f"Unable to get risk data for {token_address}, applying strict checks")
            
            # For young tokens without risk data, apply extra caution
            if token_age_hours < 24:
                if token_market_cap < 500000:
                    return False, {"reason": "New token with small market cap and unavailable risk data"}
                return True, {"reason": "New token with reasonable market cap, but no risk data available"}
            
            # For established tokens, proceed with caution
            return True, {"reason": "Established token, but no risk data available"}
        
        # Extract risk metrics
        risk_score = risk_data.get("risk_score", 0)
        risk_level = risk_data.get("risk_level", "unknown")
        is_honeypot = risk_data.get("is_honeypot", False)
        owner_percent = risk_data.get("owner_concentration", 0)
        has_lp_lock = risk_data.get("liquidity_locked", False)
        
        # Check for critical red flags
        if is_honeypot:
            return False, {"reason": "Token is a honeypot", "risk_score": risk_score}
        
        if risk_score > 80:
            return False, {"reason": "Very high risk score", "risk_score": risk_score}
        
        # Apply tighter rules for newer tokens
        if token_age_hours < 48:
            # New tokens with high owner concentration are riskier
            if owner_percent > 30:
                return False, {"reason": "New token with high owner concentration", "owner_percent": owner_percent}
            
            # New tokens without locked liquidity are riskier
            if not has_lp_lock and token_market_cap < 200000:
                return False, {"reason": "New token without locked liquidity", "has_lp_lock": has_lp_lock}
            
            # Higher risk threshold for new tokens
            if risk_score > 60:
                return False, {"reason": "New token with high risk score", "risk_score": risk_score}
        
        # Common checks for all tokens
        if owner_percent > 50:
            return False, {"reason": "Extremely high owner concentration", "owner_percent": owner_percent}
        
        # Medium-risk threshold for all tokens
        if risk_score > 70:
            return False, {"reason": "High risk score", "risk_score": risk_score}
        
        # Package security info for logging and reference
        security_info = {
            "risk_score": risk_score,
            "risk_level": risk_level,
            "owner_percent": owner_percent,
            "has_lp_lock": has_lp_lock,
            "is_honeypot": is_honeypot,
            "token_age_hours": token_age_hours,
            "is_safe": True
        }
        
        return True, security_info
    
    async def batch_verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify the safety of multiple tokens.
        
        Args:
            tokens: List of token data with addresses, age, market cap
            
        Returns:
            List of safe tokens with security info
        """
        safe_tokens = []
        
        for token in tokens:
            token_address = token.get("address")
            token_age_hours = token.get("age_hours", 0)
            token_market_cap = token.get("market_cap", 0)
            
            if not token_address:
                logger.warning("Token without address, skipping security verification")
                continue
            
            is_safe, security_info = await self.verify_token_safety(
                token_address, token_age_hours, token_market_cap
            )
            
            # Add security info to token data
            token["security_info"] = security_info
            token["is_safe"] = is_safe
            
            if is_safe:
                safe_tokens.append(token)
            else:
                logger.warning(f"Token {token.get('symbol')} ({token_address}) failed security check: {security_info.get('reason')}")
        
        return safe_tokens
    
    def get_owner_percent(self, risk_data: Dict[str, Any]) -> float:
        """Extract owner concentration percentage from risk data."""
        return risk_data.get("owner_concentration", 0)
    
    def has_locked_liquidity(self, risk_data: Dict[str, Any]) -> bool:
        """Check if token has locked liquidity."""
        return risk_data.get("liquidity_locked", False)

async def test_security_check():
    """Test the enhanced security check with known tokens."""
    
    verifier = SolanaTrackerSecurity()
    
    # Test tokens
    test_tokens = [
        {
            "name": "Time Token",
            "symbol": "TIME",
            "address": "5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump",
            "age_hours": 2.0,
            "market_cap": 80000
        },
        {
            "name": "Fair Token",
            "symbol": "FAIR",
            "address": "5nHqoAxRVMey7zVdy96S3nfusk54H5f1HCPgfdSfqNmA",
            "age_hours": 0.2,
            "market_cap": 220000
        },
        {
            "name": "Woolly",
            "symbol": "WOOLLY",
            "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
            "age_hours": 64.0,
            "market_cap": 1400000
        }
    ]
    
    safe_tokens = await verifier.batch_verify_tokens(test_tokens)
    print(f"Safe tokens: {len(safe_tokens)} out of {len(test_tokens)}")
    
    for token in test_tokens:
        is_safe = token.get("is_safe", False)
        security_info = token.get("security_info", {})
        status = "SAFE" if is_safe else "UNSAFE"
        reason = security_info.get("reason", "No specific reason")
        
        print(f"{token['symbol']}: {status} - {reason}")
    
    await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_security_check())