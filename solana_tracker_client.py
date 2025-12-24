#!/usr/bin/env python3
"""
Solana Tracker Security API Client

This module provides a client for the Solana Tracker API to get security and risk
information for Solana tokens.
"""

import os
import time
import json
import re
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("solana_tracker")

# Import key manager for automatic API key fallback
from solana_tracker_key_manager import get_key_manager

API_BASE_URL = "https://data.solanatracker.io/v1"

# Cache settings
CACHE_FILE = "data/solana_tracker_cache.json"
CACHE_EXPIRY = 3600  # 1 hour
os.makedirs("data", exist_ok=True)

class SolanaTrackerAPIClient:
    """
    Client for the Solana Tracker API to get security and risk information
    for Solana tokens.
    """
    
    def __init__(self):
        """Initialize the Solana Tracker API client"""
        # 🔑 Use centralized key manager with automatic fallback
        self.key_manager = get_key_manager()
        self.api_key = self.key_manager.get_active_key()
        self.cache = {}
        self.session = None
        self.last_request_time = 0
        self.request_interval = 2  # 2 seconds between requests to avoid rate limits
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_count = 0
        self.failure_threshold = 5
        self._load_cache()
    
    def _refresh_api_key(self):
        """Refresh API key from key manager after a fallback"""
        self.api_key = self.key_manager.get_active_key()
    
    def _load_cache(self):
        """Load cache from file"""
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
                    logger.info(f"Loaded {len(self.cache)} items from Solana Tracker API cache")
        except Exception as e:
            logger.error(f"Error loading Solana Tracker API cache: {e}")
            self.cache = {}
    
    def _save_cache(self):
        """Save cache to file"""
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self.cache, f)
        except Exception as e:
            logger.error(f"Error saving Solana Tracker API cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            cache_entry = self.cache[key]
            current_time = time.time()
            
            if current_time - cache_entry.get("timestamp", 0) < CACHE_EXPIRY:
                return cache_entry.get("data")
                
        return None
    
    def _add_to_cache(self, key: str, value: Any):
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = {
            "data": value,
            "timestamp": time.time()
        }
        
        # Save to disk if we have a lot of items or it's been a while
        if len(self.cache) % 10 == 0:
            self._save_cache()
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning("Circuit breaker opened for Solana Tracker API due to repeated failures")
    
    def _check_circuit_breaker(self) -> bool:
        """
        Check if circuit breaker is open.
        
        Returns:
            True if circuit is closed (requests allowed), False if open
        """
        if not self.circuit_open:
            return True
            
        current_time = time.time()
        if current_time - self.circuit_open_time > self.circuit_reset_timeout:
            self.circuit_open = False
            self.failure_count = 0
            logger.info("Circuit breaker reset for Solana Tracker API")
            return True
            
        return False
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _make_request(self, endpoint: str, method: str = "GET", 
                           params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """
        Make a request to the Solana Tracker API.
        
        Args:
            endpoint: API endpoint to call
            method: HTTP method (GET or POST)
            params: Query parameters for the request
            
        Returns:
            Response data or None on failure
        """
        # Check circuit breaker
        if not self._check_circuit_breaker():
            logger.warning(f"Circuit breaker open, skipping request to {endpoint}")
            return None
        
        # Rate limiting
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        
        if time_since_last_request < self.request_interval:
            await asyncio.sleep(self.request_interval - time_since_last_request)
        
        self.last_request_time = time.time()
        
        # Make the request
        await self.ensure_session()
        
        url = f"{API_BASE_URL}/{endpoint}"
        
        # Try multiple header formats to ensure compatibility
        headers = {
            "x-api-key": self.api_key,
            "X-API-KEY": self.api_key,
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": "SolanaTokenScanner/2.0"
        }
        
        try:
            # Log the request (without the full API key for security)
            masked_key = self.api_key[:5] + "..." + self.api_key[-5:] if len(self.api_key or "") > 10 else "Not set"
            logger.debug(f"Making request to Solana Tracker API: {url} with API key {masked_key}")
            
            if method.upper() == "GET":
                async with self.session.get(url, headers=headers, params=params, timeout=10) as response:
                    if response.status == 200:
                        result = await response.json()
                        # Reset failure count on success
                        self.failure_count = 0
                        logger.debug(f"Successfully retrieved data from {endpoint}")
                        return result
                    else:
                        response_text = await response.text()
                        logger.warning(f"Solana Tracker API returned status code {response.status} for {endpoint}: {response_text[:200]}")
                        
                        # 🔑 Handle 403 with API key fallback
                        if response.status == 403:
                            if self.key_manager.report_key_failure(403, response_text):
                                self._refresh_api_key()
                                logger.info("🔄 Retrying with backup API key...")
                                # Update headers with new key
                                retry_headers = {
                                    "x-api-key": self.api_key,
                                    "X-API-KEY": self.api_key,
                                    "Authorization": f"Bearer {self.api_key}",
                                    "Accept": "application/json",
                                    "User-Agent": "SolanaTokenScanner/2.0"
                                }
                                async with self.session.get(url, headers=retry_headers, params=params, timeout=10) as retry_response:
                                    if retry_response.status == 200:
                                        result = await retry_response.json()
                                        logger.info("✅ Backup key successful!")
                                        self.failure_count = 0
                                        return result
                                    else:
                                        retry_text = await retry_response.text()
                                        logger.error(f"❌ Backup key also failed: {retry_response.status}")
                                        self.key_manager.report_key_failure(retry_response.status, retry_text)
                            else:
                                logger.error("❌ All API keys exhausted - please add more credits")
                            return None
                        
                        # Increment failure counter
                        self.failure_count += 1
                        
                        # Try alternative endpoint format if we get a 404
                        if response.status == 404 and "/v1/" in url:
                            alt_url = url.replace("/v1/", "/api/v1/")
                            logger.info(f"Trying alternative endpoint format: {alt_url}")
                            
                            async with self.session.get(alt_url, headers=headers, params=params, timeout=10) as alt_response:
                                if alt_response.status == 200:
                                    result = await alt_response.json()
                                    logger.info(f"Successfully retrieved data from alternative endpoint")
                                    self.failure_count = 0
                                    return result
                                else:
                                    alt_text = await alt_response.text()
                                    logger.warning(f"Alternative endpoint also failed with status {alt_response.status}: {alt_text[:200]}")
                        
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                            
                        return None
            else:
                logger.warning(f"Method {method} not supported for Solana Tracker API")
                return None
                
        except asyncio.TimeoutError:
            self.failure_count += 1
            logger.error(f"Timeout while making request to Solana Tracker API: {endpoint}")
            
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
                
            return None
        except Exception as e:
            self.failure_count += 1
            logger.error(f"Error making request to Solana Tracker API: {e}")
            
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
                
            return None
    
    async def get_token_risk_score(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token risk score from Solana Tracker API.
        
        Args:
            token_address: Token address
            
        Returns:
            Risk score data or None on failure
        """
        # Check cache first
        cache_key = f"risk_score_{token_address}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            logger.info(f"Using cached risk score data for token {token_address[:8]}...")
            return cached_data
        
        # Try multiple possible endpoints
        endpoints = [
            f"tokens/{token_address}/risk",  # Standard endpoint
            f"token/{token_address}/risk",   # Alternative format
            f"risk/{token_address}"          # Another potential format
        ]
        
        for endpoint in endpoints:
            result = await self._make_request(endpoint)
            
            if result:
                self._add_to_cache(cache_key, result)
                return result
        
        logger.warning(f"Failed to get risk score for token {token_address[:8]}...")
        return None
    
    async def process_risk_data(self, risk_data: Dict[str, Any], token_address: str) -> Dict[str, Any]:
        """
        Process and normalize risk data from Solana Tracker.
        
        Args:
            risk_data: Raw risk data from API
            token_address: Token address
            
        Returns:
            Processed security data
        """
        processed_data = {
            "token_address": token_address,
            "timestamp": time.time()
        }
        
        # Check if the response has the expected risk structure
        if "risk" in risk_data:
            risk_info = risk_data["risk"]
            
            # Extract the normalized risk score (1-10)
            processed_data["risk_score"] = risk_info.get("score", 5) * 10  # Convert 1-10 to 0-100 scale
            
            # Extract rugged status
            processed_data["is_honeypot"] = risk_info.get("rugged", False)
            
            # Check for serious risk factors
            risks = risk_info.get("risks", [])
            
            # Set default values
            processed_data["liquidity_locked"] = True  # Assume locked liquidity by default
            processed_data["owner_concentration"] = 20  # Default owner concentration
            
            for risk in risks:
                risk_name = risk.get("name", "").lower()
                risk_level = risk.get("level", "").lower()
                
                # Check for mint authority risks
                if "mint authority" in risk_name:
                    processed_data["mint_authority_enabled"] = True
                
                # Check for freeze authority risks
                if "freeze authority" in risk_name:
                    processed_data["freeze_authority_enabled"] = True
                
                # Check for LP token risks
                if "lp" in risk_name and "burn" in risk_name:
                    processed_data["liquidity_locked"] = False
                
                # Check for liquidity risks
                if ("liquidity" in risk_name and risk_level == "danger"):
                    processed_data["low_liquidity"] = True
                
                # Check for holder concentration
                if "single holder" in risk_name or "group ownership" in risk_name:
                    # Extract ownership percentage if available in the description
                    description = risk.get("description", "")
                    ownership_match = re.search(r'(\d+)%', description)
                    if ownership_match:
                        processed_data["owner_concentration"] = int(ownership_match.group(1))
                    else:
                        # If percentage not found, use a default based on risk level
                        if risk_level == "danger":
                            processed_data["owner_concentration"] = 60
                        elif risk_level == "warning":
                            processed_data["owner_concentration"] = 40
            
            # If no specific owner concentration was found, derive from risk score
            if "owner_concentration" not in processed_data:
                # Higher risk score generally means higher owner concentration
                if processed_data["risk_score"] > 70:
                    processed_data["owner_concentration"] = 50
                elif processed_data["risk_score"] > 50:
                    processed_data["owner_concentration"] = 30
                else:
                    processed_data["owner_concentration"] = 20
                    
            # Set risk level based on risk score
            if processed_data["risk_score"] >= 70:
                processed_data["risk_level"] = "high"
            elif processed_data["risk_score"] >= 40:
                processed_data["risk_level"] = "medium"
            else:
                processed_data["risk_level"] = "low"
        else:
            # If the expected structure is not found, use default values
            processed_data["risk_score"] = 50
            processed_data["risk_level"] = "medium"
            processed_data["owner_concentration"] = 20
            processed_data["liquidity_locked"] = False
            processed_data["is_honeypot"] = False
        
        logger.info(f"Processed risk data for {token_address[:8]}...: "
                   f"Score={processed_data.get('risk_score')}, "
                   f"Level={processed_data.get('risk_level')}, "
                   f"Owner%={processed_data.get('owner_concentration')}")
        
        return processed_data
    
    async def get_token_security_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive security data for a token.
        
        Args:
            token_address: Token address
            
        Returns:
            Security data or None on failure
        """
        # Check cache first
        cache_key = f"security_data_{token_address}"
        cached_data = self._get_from_cache(cache_key)
        
        if cached_data:
            logger.info(f"Using cached security data for token {token_address[:8]}...")
            return cached_data
        
        # Get risk score data
        risk_data = await self.get_token_risk_score(token_address)
        
        if risk_data:
            # Process and normalize the risk data
            security_data = await self.process_risk_data(risk_data, token_address)
            
            # Cache the processed data
            self._add_to_cache(cache_key, security_data)
            
            return security_data
        
        logger.warning(f"Failed to get security data for token {token_address[:8]}...")
        return None
    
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
        
        if not security_data:
            logger.warning(f"Could not get security data for {token_symbol} ({token_address[:8]}...)")
            
            # For established tokens, we can be more lenient if security data is missing
            if token_age_hours > 48 and token_market_cap > 500000:
                logger.info(f"Using default security values for established token {token_symbol}")
                security_data = {
                    "risk_score": 50,
                    "risk_level": "medium",
                    "owner_concentration": 30,
                    "liquidity_locked": True,
                    "is_honeypot": False,
                    "fallback": True
                }
            else:
                # For newer tokens, we need security data
                return False, {"reason": "Could not verify token security"}
        
        # Extract security info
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
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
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
                logger.warning(f"Token {token.get('symbol')} ({token.get('address')[:8]}...) failed security check: {reason}")
        
        return safe_tokens

async def test_client():
    """Test the Solana Tracker API client"""
    client = SolanaTrackerAPIClient()
    
    try:
        # Test with a sample token
        token_address = "71QXMcNExFJMvGZ88dF5Q6v5f4c36BsdvTrun61mpump"  # FATGIRLS token
        
        # Get risk score
        risk_data = await client.get_token_risk_score(token_address)
        print(f"Risk data: {risk_data}")
        
        # Get security data
        security_data = await client.get_token_security_data(token_address)
        print(f"Security data: {security_data}")
        
        # Test token verification
        token_data = {
            "address": token_address,
            "symbol": "FATGIRLS",
            "name": "FATGIRLS",
            "age_hours": 24,
            "market_cap": 500000
        }
        
        is_safe, security_info = await client.verify_token_safety(token_data)
        print(f"Token safety: {is_safe}")
        print(f"Security info: {security_info}")
        
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_client())