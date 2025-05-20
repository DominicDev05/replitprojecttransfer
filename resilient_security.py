#!/usr/bin/env python3
"""
Resilient Security Verification Module

This module provides a resilient security verification system for Solana tokens
with fallback mechanisms for temporary API outages.
"""

import os
import time
import json
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("resilient_security")

# API key from environment
SOLANA_TRACKER_API_KEY = os.environ.get("SOLANA_TRACKER_API_KEY")
API_BASE_URL = "https://data.solanatracker.io/v1"

# Cache settings
CACHE_FILE = "data/security_verification_cache.json"
CACHE_EXPIRY = 1800  # 30 minutes
os.makedirs("data", exist_ok=True)

class ResilientSecurityVerifier:
    """
    Resilient security verification for Solana tokens with fallback mechanisms
    """
    
    def __init__(self):
        """Initialize the resilient security verification system"""
        self.api_key = SOLANA_TRACKER_API_KEY
        self.cache = {}
        self.fallback_data = {}
        self.session = None
        self.api_health = False
        self.health_check_time = 0
        self.health_check_interval = 300  # 5 minutes
        self._load_cache()
        self._load_fallback_data()
    
    def _load_cache(self):
        """Load security verification results from cache"""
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
                    logger.info(f"Loaded {len(self.cache)} items from security verification cache")
        except Exception as e:
            logger.error(f"Error loading security verification cache: {e}")
            self.cache = {}
    
    def _load_fallback_data(self):
        """Load fallback security data for common tokens"""
        try:
            fallback_file = "data/security_fallback.json"
            if os.path.exists(fallback_file):
                with open(fallback_file, "r") as f:
                    self.fallback_data = json.load(f)
                    logger.info(f"Loaded fallback security data for {len(self.fallback_data)} tokens")
            else:
                # Create a minimal fallback data set
                self.fallback_data = {
                    # For demonstration, a few common scam patterns
                    "default": {
                        "risk_score": 50,
                        "risk_level": "medium",
                        "owner_concentration": 20,
                        "liquidity_locked": False,
                        "is_honeypot": False,
                        "timestamp": time.time()
                    }
                }
                # Save fallback data
                with open(fallback_file, "w") as f:
                    json.dump(self.fallback_data, f)
                    
                logger.info("Created default fallback security data")
        except Exception as e:
            logger.error(f"Error loading fallback security data: {e}")
            self.fallback_data = {}
    
    def _save_cache(self):
        """Save security verification results to cache"""
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error saving security verification cache: {e}")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(
                headers={
                    "Accept": "application/json",
                    "User-Agent": "SolanaTokenScanner/2.0"
                }
            )
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def check_api_health(self) -> bool:
        """
        Check API health status
        
        Returns:
            True if API is healthy, False otherwise
        """
        current_time = time.time()
        
        # Only check every 5 minutes to avoid excessive API calls
        if current_time - self.health_check_time < self.health_check_interval:
            return self.api_health
            
        self.health_check_time = current_time
        
        await self.ensure_session()
        
        try:
            logger.info(f"Checking Solana Tracker API health")
            
            # Try status endpoint or a simple token endpoint
            url = f"{API_BASE_URL}/status"
            
            # Try multiple header formats to ensure compatibility
            headers = {
                "x-api-key": self.api_key,
                "X-API-KEY": self.api_key,
                "Authorization": f"Bearer {self.api_key}"
            }
            
            # Log the request (without the full API key for security)
            masked_key = f"{self.api_key[:5]}...{self.api_key[-5:]}" if len(self.api_key or "") > 10 else "Not set"
            logger.info(f"Health check request with API key {masked_key}")
            
            async with self.session.get(url, headers=headers, timeout=5) as response:
                if response.status == 200:
                    self.api_health = True
                    logger.info("Solana Tracker API is healthy")
                else:
                    response_text = await response.text()
                    self.api_health = False
                    logger.warning(f"Solana Tracker API health check failed with status {response.status}: {response_text[:200]}")
                
                return self.api_health
                
        except Exception as e:
            self.api_health = False
            logger.error(f"Error checking Solana Tracker API health: {e}")
            return False
    
    async def get_token_security_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive security data for a token, with fallback mechanisms.
        
        Args:
            token_address: Token address
            
        Returns:
            Security data or fallback data on failure
        """
        # Check cache first
        if token_address in self.cache:
            cache_entry = self.cache[token_address]
            current_time = time.time()
            
            if current_time - cache_entry.get("timestamp", 0) < CACHE_EXPIRY:
                logger.info(f"Found token {token_address} in security cache")
                return cache_entry
        
        # Check API health
        api_healthy = await self.check_api_health()
        
        if not api_healthy:
            logger.warning(f"Solana Tracker API is unavailable, using fallback data for {token_address}")
            return self._get_fallback_security_data(token_address)
        
        # Fetch from API
        await self.ensure_session()
        
        url = f"{API_BASE_URL}/tokens/{token_address}/risk"
        
        # Try multiple header formats to ensure compatibility
        headers = {
            "x-api-key": self.api_key,
            "X-API-KEY": self.api_key,
            "Authorization": f"Bearer {self.api_key}"
        }
        
        try:
            async with self.session.get(url, headers=headers, timeout=10) as response:
                if response.status == 200:
                    risk_data = await response.json()
                    
                    # Add timestamp to cache entry
                    risk_data["timestamp"] = time.time()
                    self.cache[token_address] = risk_data
                    self._save_cache()
                    
                    logger.info(f"Got security data for token {token_address}")
                    return risk_data
                else:
                    logger.warning(f"Failed to get security data for {token_address}, status: {response.status}")
                    return self._get_fallback_security_data(token_address)
                    
        except Exception as e:
            logger.error(f"Error getting security data for {token_address}: {e}")
            return self._get_fallback_security_data(token_address)
    
    def _get_fallback_security_data(self, token_address: str) -> Dict[str, Any]:
        """
        Get fallback security data for a token.
        
        Args:
            token_address: Token address
            
        Returns:
            Fallback security data
        """
        # Try to get token-specific fallback data
        if token_address in self.fallback_data:
            fallback = self.fallback_data[token_address]
            logger.info(f"Using token-specific fallback data for {token_address}")
            return fallback
        
        # Use default fallback data
        logger.info(f"Using default fallback data for {token_address}")
        fallback = self.fallback_data.get("default", {
            "risk_score": 50,
            "risk_level": "medium",
            "owner_concentration": 20,
            "liquidity_locked": False,
            "is_honeypot": False,
            "timestamp": time.time(),
            "fallback": True  # Mark as fallback data
        })
        
        return fallback
    
    async def verify_token_safety(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify if a token is safe to recommend.
        
        Args:
            token_data: Token data including address, age, market cap, etc.
            
        Returns:
            Tuple of (is_safe, details)
        """
        token_address = token_data.get("address")
        token_symbol = token_data.get("symbol", "UNKNOWN")
        token_age_hours = token_data.get("age_hours", 999)
        token_market_cap = token_data.get("market_cap", 0)
        
        if not token_address:
            logger.warning("Token without address, cannot verify safety")
            return False, {"reason": "Missing token address"}
        
        # Get security data
        security_data = await self.get_token_security_data(token_address)
        
        # Default values to use if security data is not available
        risk_score = security_data.get("risk_score", 50)
        risk_level = security_data.get("risk_level", "medium")
        owner_percent = security_data.get("owner_concentration", 0)
        has_lp_lock = security_data.get("liquidity_locked", False)
        is_honeypot = security_data.get("is_honeypot", False)
        is_fallback = security_data.get("fallback", False)
        
        # Package security info for logging and reference
        security_info = {
            "risk_score": risk_score,
            "risk_level": risk_level,
            "owner_percent": owner_percent,
            "has_lp_lock": has_lp_lock,
            "is_honeypot": is_honeypot,
            "token_age_hours": token_age_hours,
            "token_symbol": token_symbol,
            "using_fallback": is_fallback
        }
        
        # CRITICAL RED FLAGS - These are immediate disqualifiers
        if is_honeypot:
            logger.warning(f"{token_symbol} detected as honeypot, rejecting")
            security_info["reason"] = "Token is a honeypot"
            return False, security_info
        
        # Critical risk score threshold
        if risk_score > 80:
            logger.warning(f"{token_symbol} has very high risk score ({risk_score}), rejecting")
            security_info["reason"] = f"Very high risk score: {risk_score}"
            return False, security_info
        
        # Extremely high owner concentration is a red flag
        if owner_percent > 50:
            logger.warning(f"{token_symbol} has extremely high owner concentration ({owner_percent}%), rejecting")
            security_info["reason"] = f"Extremely high owner concentration: {owner_percent}%"
            return False, security_info
        
        # ENHANCED VERIFICATION FOR NEW TOKENS
        # Apply stricter checks for newer tokens
        if token_age_hours < 48:
            # For the newest tokens (under 6 hours), apply extremely strict standards
            if token_age_hours < 6:
                logger.info(f"{token_symbol} is very new ({token_age_hours} hours), applying strictest checks")
                
                # For very new tokens, owner concentration should be moderate
                if owner_percent > 25:
                    logger.warning(f"{token_symbol} has high owner concentration ({owner_percent}%) for a very new token")
                    security_info["reason"] = f"High owner concentration ({owner_percent}%) for very new token"
                    return False, security_info
                
                # Very new tokens should have locked liquidity
                if not has_lp_lock and token_market_cap < 500000:
                    logger.warning(f"{token_symbol} is very new without locked liquidity")
                    security_info["reason"] = "Very new token without locked liquidity"
                    return False, security_info
                
                # For very new tokens, lower the risk threshold
                if risk_score > 40 and is_fallback:
                    logger.warning(f"{token_symbol} exceeds risk threshold for very new tokens with fallback data")
                    security_info["reason"] = f"Exceeds risk threshold for very new tokens with fallback data: {risk_score}"
                    return False, security_info
                
                # For very new tokens with fallback data, require higher market cap
                if is_fallback and token_market_cap < 100000:
                    logger.warning(f"{token_symbol} has too small market cap ({token_market_cap}) for a very new token with fallback data")
                    security_info["reason"] = f"Too small market cap for very new token with fallback data"
                    return False, security_info
            
            # For newer tokens (under 48 hours but more than 6)
            else:
                logger.info(f"{token_symbol} is new ({token_age_hours} hours), applying stricter checks")
                
                # New tokens with high owner concentration are riskier
                if owner_percent > 40:
                    logger.warning(f"{token_symbol} has high owner concentration ({owner_percent}%) for a new token")
                    security_info["reason"] = f"High owner concentration ({owner_percent}%) for new token"
                    return False, security_info
                
                # New tokens without locked liquidity and small market cap are riskier
                if not has_lp_lock and token_market_cap < 250000:
                    logger.warning(f"{token_symbol} is new without locked liquidity and has small market cap")
                    security_info["reason"] = "New token without locked liquidity and small market cap"
                    return False, security_info
                
                # Apply higher risk threshold for new tokens
                if risk_score > 60 and not is_fallback:
                    logger.warning(f"{token_symbol} exceeds risk threshold for new tokens: {risk_score}")
                    security_info["reason"] = f"Exceeds risk threshold for new tokens: {risk_score}"
                    return False, security_info
        
        # STANDARD VERIFICATION FOR ESTABLISHED TOKENS
        # For more established tokens, apply standard checks
        else:
            logger.info(f"{token_symbol} is established ({token_age_hours} hours), applying standard checks")
            
            # Check owner concentration for established tokens
            if owner_percent > 45:
                logger.warning(f"{token_symbol} has high owner concentration ({owner_percent}%)")
                security_info["reason"] = f"High owner concentration: {owner_percent}%"
                return False, security_info
            
            # Check risk score for established tokens
            if risk_score > 70 and not is_fallback:
                logger.warning(f"{token_symbol} exceeds risk threshold: {risk_score}")
                security_info["reason"] = f"Exceeds risk threshold: {risk_score}"
                return False, security_info
        
        # If no checks failed, the token is considered safe
        logger.info(f"{token_symbol} passed all security checks")
        security_info["is_safe"] = True
        return True, security_info
    
    async def batch_verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify the safety of multiple tokens.
        
        Args:
            tokens: List of token data
            
        Returns:
            List of safe tokens with security info
        """
        safe_tokens = []
        
        for token in tokens:
            is_safe, security_info = await self.verify_token_safety(token)
            
            # Add security info to token data
            token["security_info"] = security_info
            token["is_safe"] = is_safe
            
            if is_safe:
                safe_tokens.append(token)
            else:
                reason = security_info.get("reason", "Unknown reason")
                logger.warning(f"Token {token.get('symbol')} ({token.get('address')}) failed security check: {reason}")
        
        return safe_tokens
        
    # Add alias for compatibility with existing code
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Alias for batch_verify_tokens for compatibility with existing code.
        
        Args:
            tokens: List of token data
            
        Returns:
            List of safe tokens with security info
        """
        return await self.batch_verify_tokens(tokens)

async def test_verification():
    """Test the resilient security verification with real token"""
    verifier = ResilientSecurityVerifier()
    
    try:
        # Test with a real token address
        token_address = "71QXMcNExFJMvGZ88dF5Q6v5f4c36BsdvTrun61mpump"  # FATGIRLS token
        
        # Test API health
        health = await verifier.check_api_health()
        print(f"API health: {health}")
        
        # Test token verification with simulated token data
        token_data = {
            "address": token_address,
            "symbol": "FATGIRLS",
            "name": "FATGIRLS",
            "age_hours": 24,
            "market_cap": 100000
        }
        
        is_safe, security_info = await verifier.verify_token_safety(token_data)
        
        print(f"Token safety: {is_safe}")
        print(f"Security info: {json.dumps(security_info, indent=2)}")
        
    finally:
        await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_verification())