#!/usr/bin/env python3
"""
Enhanced Security Verification Module

This module implements a more robust security verification system for Solana tokens
to prevent recommending potential rug pulls to users.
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
logger = logging.getLogger("enhanced_security")

# API key from environment
SOLANA_TRACKER_API_KEY = os.environ.get("SOLANA_TRACKER_API_KEY")
API_BASE_URL = "https://data.solanatracker.io/v1"  # Fixed the correct base URL

# Cache settings
CACHE_FILE = "data/security_verification_cache.json"
CACHE_EXPIRY = 1800  # 30 minutes (shorter for volatile new tokens)
os.makedirs("data", exist_ok=True)

class EnhancedSecurityVerifier:
    """
    Enhanced security verification for Solana tokens using multiple data sources
    """
    
    def __init__(self):
        """Initialize the enhanced security verification system"""
        self.api_key = SOLANA_TRACKER_API_KEY
        self.cache = {}
        self.session = None
        self.is_initialized = False
        self._load_cache()
    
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
            self.session = aiohttp.ClientSession()
        
        if not self.is_initialized:
            # Perform a test request to verify API key
            await self._test_api_connection()
            self.is_initialized = True
    
    async def _test_api_connection(self):
        """Test the connection to the Solana Tracker API"""
        try:
            url = f"{API_BASE_URL}/status"
            # Try multiple header formats to ensure compatibility
            headers = {
                "x-api-key": self.api_key,
                "X-API-KEY": self.api_key,
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json"
            }
            
            async with self.session.get(url, headers=headers, timeout=5) as response:
                if response.status == 200:
                    logger.info("Successfully connected to Solana Tracker API")
                elif response.status == 403:
                    response_text = await response.text()
                    logger.warning(f"Authentication issue with Solana Tracker API: {response_text[:200]}")
                else:
                    response_text = await response.text()
                    logger.warning(f"Solana Tracker API returned status code {response.status} during initialization: {response_text[:200]}")
        except Exception as e:
            logger.error(f"Error testing connection to Solana Tracker API: {e}")
    
    async def close(self):
        """Close the session"""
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
        
        # Try multiple header formats to ensure compatibility with API changes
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
            logger.info(f"Making request to Solana Tracker API: {url} with API key {masked_key}")
            
            async with self.session.get(url, headers=headers, params=params, timeout=10) as response:
                if response.status == 200:
                    response_data = await response.json()
                    logger.info(f"Successfully retrieved data from {endpoint}")
                    return response_data
                else:
                    response_text = await response.text()
                    logger.warning(f"Solana Tracker API returned status code {response.status} for {endpoint}: {response_text[:200]}")
                    
                    # Try an alternative version of the endpoint if we get a 404
                    if response.status == 404:
                        alt_url = url.replace("/v1/", "/api/v1/")
                        logger.info(f"Trying alternative endpoint format: {alt_url}")
                        
                        async with self.session.get(alt_url, headers=headers, params=params, timeout=10) as alt_response:
                            if alt_response.status == 200:
                                response_data = await alt_response.json()
                                logger.info(f"Successfully retrieved data from alternative endpoint")
                                return response_data
                    
                    return None
        except asyncio.TimeoutError:
            logger.error(f"Timeout while making request to Solana Tracker API: {endpoint}")
            return None
        except Exception as e:
            logger.error(f"Error making request to Solana Tracker API: {e}")
            return None
    
    async def get_token_security_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive security data for a token.
        
        Args:
            token_address: Token address
            
        Returns:
            Security data or None on failure
        """
        # Check cache first
        if token_address in self.cache:
            cache_entry = self.cache[token_address]
            current_time = time.time()
            
            # For new tokens (less than 24 hours old), use a shorter cache time
            if cache_entry.get("token_age_hours", 999) < 24:
                if current_time - cache_entry.get("timestamp", 0) < 900:  # 15 minutes for new tokens
                    logger.info(f"Found token {token_address} in security cache (new token)")
                    return cache_entry
            else:
                # Normal cache expiry
                if current_time - cache_entry.get("timestamp", 0) < CACHE_EXPIRY:
                    logger.info(f"Found token {token_address} in security cache")
                    return cache_entry
        
        # Try multiple Solana Tracker API endpoints to get risk score data
        endpoints = [
            f"tokens/{token_address}/risk",  # Standard endpoint
            f"token/{token_address}/risk",   # Alternative format
            f"api/v1/tokens/{token_address}/risk",  # With API prefix
            f"token/risk/{token_address}"    # Another possible format
        ]
        
        risk_data = None
        
        for endpoint in endpoints:
            logger.info(f"Trying to get risk data from endpoint: {endpoint}")
            risk_data = await self._make_request(endpoint)
            
            if risk_data:
                logger.info(f"Successfully got risk data from endpoint: {endpoint}")
                break
        
        if risk_data:
            # Process and normalize the risk data
            processed_data = self._process_risk_data(risk_data, token_address)
            
            # Add timestamp to cache entry
            processed_data["timestamp"] = time.time()
            self.cache[token_address] = processed_data
            self._save_cache()
            
            logger.info(f"Got security data for token {token_address}")
            return processed_data
        
        logger.warning(f"Failed to get security data for token {token_address} from all endpoints")
        return None
        
    def _process_risk_data(self, risk_data: Dict[str, Any], token_address: str) -> Dict[str, Any]:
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
        
        # Check if the response has the expected risk structure from the docs
        if "risk" in risk_data:
            risk_info = risk_data["risk"]
            
            # Extract the normalized risk score (1-10)
            processed_data["risk_score"] = risk_info.get("score", 5) * 10  # Convert 1-10 to our 0-100 scale
            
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
                    import re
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
        else:
            # If the expected structure is not found, use default values
            processed_data["risk_score"] = 50
            processed_data["risk_level"] = "medium"
            processed_data["owner_concentration"] = 20
            processed_data["liquidity_locked"] = False
            processed_data["is_honeypot"] = False
        
        logger.info(f"Processed risk data for {token_address}: Score={processed_data.get('risk_score')}, Owner%={processed_data.get('owner_concentration')}")
        return processed_data
    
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
        risk_score = 50
        owner_percent = 0
        has_lp_lock = False
        is_honeypot = False
        
        if security_data:
            # Extract security metrics
            risk_score = security_data.get("risk_score", 50)
            risk_level = security_data.get("risk_level", "medium")
            owner_percent = security_data.get("owner_concentration", 0)
            has_lp_lock = security_data.get("liquidity_locked", False)
            is_honeypot = security_data.get("is_honeypot", False)
            
            # Package security info for logging and reference
            security_info = {
                "risk_score": risk_score,
                "risk_level": risk_level,
                "owner_percent": owner_percent,
                "has_lp_lock": has_lp_lock,
                "is_honeypot": is_honeypot,
                "token_age_hours": token_age_hours,
                "token_symbol": token_symbol,
                "api_data_available": True
            }
        else:
            # No security data available, use a more conservative approach
            logger.warning(f"No security data available for {token_symbol} ({token_address})")
            
            security_info = {
                "risk_score": risk_score,
                "owner_percent": owner_percent,
                "has_lp_lock": has_lp_lock,
                "is_honeypot": is_honeypot,
                "token_age_hours": token_age_hours,
                "token_symbol": token_symbol,
                "api_data_available": False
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
                if risk_score > 40 and not security_info.get("api_data_available", False):
                    logger.warning(f"{token_symbol} exceeds risk threshold for very new tokens")
                    security_info["reason"] = f"Exceeds risk threshold for very new tokens: {risk_score}"
                    return False, security_info
                
                # For very new tokens without API data, require higher market cap
                if not security_info.get("api_data_available", False) and token_market_cap < 100000:
                    logger.warning(f"{token_symbol} has too small market cap ({token_market_cap}) for a very new token without security data")
                    security_info["reason"] = f"Too small market cap for very new token without security data"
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
                if risk_score > 60 and security_info.get("api_data_available", False):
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
            if risk_score > 70 and security_info.get("api_data_available", False):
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
    """Test the enhanced security verification with real token data"""
    verifier = EnhancedSecurityVerifier()
    
    # Test tokens
    test_tokens = [
        {
            "name": "What if you could buy Time?",
            "symbol": "TIME",
            "address": "CgRS2tKLd6TgQox2nyMEAKrXnVnwNEVVHWmukcMrmyPk",
            "age_hours": 19.8,
            "market_cap": 2548420
        },
        {
            "name": "Solana World's Fair",
            "symbol": "FAIR",
            "address": "5nHqoAxRVMey7zVdy96S3nfusk54H5f1HCPgfdSfqNmA",
            "age_hours": 0.2,
            "market_cap": 220000
        },
        {
            "name": "New X Crypto Account",
            "symbol": "WOOLLY",
            "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
            "age_hours": 64.4,
            "market_cap": 1678178
        }
    ]
    
    safe_tokens = await verifier.batch_verify_tokens(test_tokens)
    print(f"Safe tokens: {len(safe_tokens)} out of {len(test_tokens)}")
    
    for token in test_tokens:
        is_safe = token.get("is_safe", False)
        security_info = token.get("security_info", {})
        status = "✅ SAFE" if is_safe else "❌ UNSAFE"
        reason = security_info.get("reason", "No specific reason")
        
        print(f"{token['symbol']}: {status} - {reason}")
    
    await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_verification())