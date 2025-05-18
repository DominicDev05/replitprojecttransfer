#!/usr/bin/env python3
"""
Enhanced Security Verification Module

This module provides comprehensive security verification for tokens,
using multiple security services including Solana Tracker's Rugcheck API for honeypot detection
and contract vulnerability scanning.

Key features:
1. Solana Tracker's Rugcheck API integration for comprehensive analysis
2. Multi-layered verification approach
3. Fallback verification mechanisms
4. Caching for efficient processing
5. Configurable verification thresholds
"""

import os
import time
import json
import asyncio
import logging
import traceback
import aiohttp
import random
import re
import base64
import hmac
import hashlib
from datetime import datetime
from typing import Dict, List, Any, Set, Optional, Tuple
from solana_tracker_client import SolanaTrackerClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("enhanced_security_verification")

# Constants
DATA_DIR = "data"
CACHE_FILE = os.path.join(DATA_DIR, "security_cache.json")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
SOLANA_TRACKER_API_KEY = os.environ.get("SOLANA_TRACKER_API_KEY", "a0b3072d-1479-4b79-a501-ec581d867cf8")
MAX_RISK_SCORE = 70.0  # Maximum acceptable risk score (0-100)

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class EnhancedSecurityVerifier:
    """
    Enhanced security verification for tokens.
    
    Features:
    - GoPlus security API integration
    - Multi-layered verification approach
    - Fallback verification mechanisms
    - Caching for efficient processing
    """
    
    def __init__(self):
        """Initialize the enhanced security verifier"""
        self.session = None
        self.rate_limiter = asyncio.Semaphore(5)  # Limit to 5 concurrent requests
        
        # Initialize Solana Tracker client
        self.solana_tracker_client = SolanaTrackerClient()
        
        # Cache settings
        self.cache = {}
        self.cache_ttl = 86400  # 24 hours for security info (slower to change)
        self.load_cache()
        
        # Circuit breaker settings
        self.circuit_open = False
        self.circuit_open_time = 0
        self.circuit_reset_timeout = 300  # 5 minutes
        self.failure_threshold = 5
        self.failure_count = 0
        
        logger.info("Enhanced security verifier initialized with Solana Tracker integration")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
            logger.info("Created new aiohttp session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed aiohttp session")
            
        # Close Solana Tracker client
        await self.solana_tracker_client.close()
    
    def load_cache(self):
        """Load cache from file"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r") as f:
                    cache_data = json.load(f)
                    # Filter out expired entries
                    current_time = time.time()
                    self.cache = {
                        k: v for k, (timestamp, v) in cache_data.items()
                        if current_time - timestamp < self.cache_ttl
                    }
                logger.info(f"Loaded {len(self.cache)} cache entries from {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def save_cache(self):
        """Save cache to file"""
        try:
            # Prepare cache data with timestamps
            cache_data = {
                k: (time.time(), v) for k, v in self.cache.items()
            }
            with open(CACHE_FILE, "w") as f:
                json.dump(cache_data, f)
            logger.info(f"Saved {len(self.cache)} cache entries to {CACHE_FILE}")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Verify security of multiple tokens.
        
        Args:
            tokens: List of token dictionaries to verify
            
        Returns:
            Dictionary with 'passed' and 'rejected' token lists
        """
        if not tokens:
            return {"passed": [], "rejected": []}
        
        # Ensure session is active
        await self.ensure_session()
        
        # Process tokens concurrently with rate limiting
        tasks = []
        for token in tokens:
            task = asyncio.create_task(self._verify_token_security(token))
            tasks.append(task)
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        passed_tokens = []
        rejected_tokens = []
        
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error verifying token security: {result}")
                # Add to rejected tokens if verification failed
                rejected_tokens.append(tokens[i])
            elif isinstance(result, dict):
                if result.get("passed", False):
                    # Add security info to token
                    tokens[i]["security_info"] = result.get("security_info", {})
                    passed_tokens.append(tokens[i])
                else:
                    # Add failure reason to token
                    tokens[i]["rejection_reason"] = result.get("reason", "Security check failed")
                    rejected_tokens.append(tokens[i])
        
        logger.info(f"Security verification complete: {len(passed_tokens)} passed, {len(rejected_tokens)} rejected")
        
        # Save cache
        self.save_cache()
        
        return {
            "passed": passed_tokens,
            "rejected": rejected_tokens
        }
    
    async def _verify_token_security(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify security of a single token.
        
        Args:
            token: Token dictionary to verify
            
        Returns:
            Verification result dictionary
        """
        token_address = token.get("address", "")
        token_symbol = token.get("symbol", "")
        
        if not token_address:
            return {"passed": False, "reason": "Missing token address"}
        
        # Check cache first
        cache_key = f"security:{token_address}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"Using cached security verification for {token_symbol}")
            return cached_result
        
        try:
            # Try with Solana Tracker's Rugcheck API first
            solana_tracker_result = await self._verify_with_solana_tracker(token_address, token)
            if solana_tracker_result:
                # Cache the result
                self._add_to_cache(cache_key, solana_tracker_result)
                return solana_tracker_result
            logger.info(f"Verifying security for {token_symbol} ({token_address})")
            
            # Try fallback security verification if needed
            fallback_result = await self._verify_with_fallback(token_address, token)
            
            if fallback_result:
                # Fallback verification succeeded
                security_info = fallback_result
                security_info["verified_by"] = "GoPlus"
            else:
                # Fallback to basic verification
                fallback_result = await self._verify_with_fallback(token_address, token)
                security_info = fallback_result
                security_info["verified_by"] = "Fallback"
            
            # Determine if token passes security verification
            is_honeypot = security_info.get("is_honeypot", False)
            has_high_risk = security_info.get("has_high_risk", False)
            owner_percent = security_info.get("owner_percent", 0)
            
            if is_honeypot:
                # Token failed verification
                result = {
                    "passed": False,
                    "reason": "Detected as honeypot",
                    "security_info": security_info
                }
            elif has_high_risk:
                # Token failed verification
                result = {
                    "passed": False,
                    "reason": "High security risk detected",
                    "security_info": security_info
                }
            elif owner_percent > 80:
                # Token failed verification
                result = {
                    "passed": False,
                    "reason": f"Owner concentration too high: {owner_percent}%",
                    "security_info": security_info
                }
            else:
                # Token passed verification
                result = {
                    "passed": True,
                    "security_info": security_info
                }
            
            # Cache the result
            self._add_to_cache(cache_key, result)
            
            return result
            
        except Exception as e:
            logger.error(f"Error verifying token {token_symbol} security: {e}")
            logger.error(traceback.format_exc())
            return {"passed": False, "reason": f"Verification error: {str(e)}"}
    
    async def _verify_with_solana_tracker(self, token_address: str, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Verify token security using Solana Tracker's Rugcheck API.
        
        Args:
            token_address: Token contract address
            token: Token data dictionary
            
        Returns:
            Security verification result dictionary or None on failure
        """
        token_symbol = token.get("symbol", "Unknown")
        
        try:
            # Ensure Solana Tracker client has an active session
            await self.solana_tracker_client.ensure_session()
            
            # Verify token safety using Solana Tracker
            is_safe, details = await self.solana_tracker_client.verify_token_safety(
                token_address,
                max_risk_score=70.0  # Configure risk threshold
            )
            
            # Extract risk information from the details
            risk_score = details.get("risk_score", 100)
            fallback_used = details.get("fallback_used", False)
            warning = details.get("warning", None)
            
            logger.info(f"Solana Tracker security verification for {token_symbol}: "
                       f"Risk score: {risk_score}, Safe: {is_safe}")
            
            # Add additional context to the result
            result = {
                "passed": is_safe,
                "security_info": {
                    "provider": "solana_tracker",
                    "risk_score": risk_score,
                    "details": details,
                    "verified_at": datetime.now().isoformat(),
                    "fallback_used": fallback_used
                }
            }
            
            if not is_safe:
                result["reason"] = f"Failed Solana Tracker security check (risk score: {risk_score})"
            
            # Add warning message if using fallback
            if warning:
                result["warning"] = warning
            
            return result
                return None
                
        except Exception as e:
            logger.error(f"Error verifying {token_symbol} with Solana Tracker: {str(e)}")
            return None
            
    async def _verify_with_fallback(self, token_address: str, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Verify token security using fallback methods when Solana Tracker is unavailable.
        
        Args:
            token_address: Token contract address
            token: Token dictionary
            
        Returns:
            Security information dictionary or None on failure
        """
        token_symbol = token.get("symbol", "Unknown")
        
        logger.warning(f"Using fallback security verification for {token_symbol}")
        # For fallback, we'll use a more lenient approach based on what we know
        
        # Check circuit breaker
        if self.circuit_open:
            current_time = time.time()
            if current_time - self.circuit_open_time < self.circuit_reset_timeout:
                logger.warning("Circuit breaker open, skipping GoPlus API request")
                return None
            else:
                # Reset circuit breaker
                logger.info("Resetting circuit breaker")
                self.circuit_open = False
                self.failure_count = 0
        
        try:
            # Prepare GoPlus API request
            base_url = "https://api.gopluslabs.io/api/v1"
            endpoint = f"/token_security/56/{token_address}"  # BSC chain for now
            url = f"{base_url}{endpoint}"
            
            # Prepare auth headers
            timestamp = str(int(time.time()))
            nonce = str(random.randint(1000000, 9999999))
            
            # Create signature
            message = f"{timestamp}{nonce}{endpoint}"
            signature = self._generate_goplus_signature(message, GOPLUS_API_SECRET)
            
            headers = {
                "X-API-KEY": GOPLUS_API_KEY,
                "X-API-TIMESTAMP": timestamp,
                "X-API-NONCE": nonce,
                "X-API-SIGNATURE": signature,
                "Accept": "application/json"
            }
            
            async with self.rate_limiter:
                async with self.session.get(url, headers=headers) as response:
                    if response.status != 200:
                        logger.error(f"Error from GoPlus API: {response.status}")
                        self.failure_count += 1
                        if self.failure_count >= self.failure_threshold:
                            self._open_circuit_breaker()
                        return None
                    
                    # Parse response
                    data = await response.json()
                    
                    # Check if API returned an error
                    if data.get("code") != 1:
                        logger.error(f"GoPlus API error: {data.get('message', 'Unknown error')}")
                        return None
                    
                    # Extract security info
                    security_data = data.get("result", {}).get(token_address.lower(), {})
                    
                    if not security_data:
                        logger.warning(f"No security data for token {token_address}")
                        return None
                    
                    # Process security data
                    is_honeypot = security_data.get("is_honeypot", "0") == "1"
                    has_high_risk = False
                    owner_percent = 0
                    
                    # Check for high-risk flags
                    anti_whale = security_data.get("anti_whale_modifiable", "0") == "1"
                    has_mint = security_data.get("can_mint", "0") == "1"
                    has_blacklist = security_data.get("is_blacklisted", "0") == "1"
                    
                    # Check owner concentration
                    holder_info = security_data.get("holder_count", {})
                    if holder_info:
                        top_holders = []
                        for key, value in holder_info.items():
                            if key.startswith("top_"):
                                try:
                                    holder_percent = float(value.replace("%", ""))
                                    top_holders.append(holder_percent)
                                except ValueError:
                                    pass
                        
                        if top_holders and len(top_holders) > 0:
                            owner_percent = top_holders[0]  # Top holder percentage
                    
                    # Check trading status
                    is_in_dex = security_data.get("is_in_dex", "0") == "1"
                    is_tradable = is_in_dex
                    
                    # Check contract source
                    is_open_source = security_data.get("is_open_source", "0") == "1"
                    
                    # Check high risk flags combination
                    if has_mint and (has_blacklist or not is_open_source):
                        has_high_risk = True
                    
                    # Reset failure counter on success
                    self.failure_count = 0
                    
                    return {
                        "is_honeypot": is_honeypot,
                        "has_high_risk": has_high_risk,
                        "owner_percent": owner_percent,
                        "is_open_source": is_open_source,
                        "is_tradable": is_tradable,
                        "can_mint": has_mint,
                        "has_blacklist": has_blacklist,
                        "anti_whale_modifiable": anti_whale,
                        "raw_data": security_data
                    }
                    
        except Exception as e:
            logger.error(f"Error in GoPlus API request: {e}")
            self.failure_count += 1
            if self.failure_count >= self.failure_threshold:
                self._open_circuit_breaker()
            return None
    
    def _generate_goplus_signature(self, message: str, secret: str) -> str:
        """
        Generate GoPlus API signature.
        
        Args:
            message: Message to sign
            secret: API secret
            
        Returns:
            Signature string
        """
        try:
            # Convert message and secret to bytes
            message_bytes = message.encode('utf-8')
            secret_bytes = secret.encode('utf-8')
            
            # Calculate HMAC-SHA256
            hmac_obj = hmac.new(secret_bytes, message_bytes, hashlib.sha256)
            signature = hmac_obj.hexdigest()
            
            return signature
            
        except Exception as e:
            logger.error(f"Error generating GoPlus signature: {e}")
            return ""
    
    async def _verify_with_fallback(self, token_address: str, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify token security using fallback methods when GoPlus is unavailable.
        
        Args:
            token_address: Token contract address
            token: Token dictionary
            
        Returns:
            Security information dictionary
        """
        try:
            # Default security values
            security_info = {
                "is_honeypot": False,
                "has_high_risk": False,
                "owner_percent": 0,
                "is_open_source": True,
                "is_tradable": True,
                "can_mint": False,
                "has_blacklist": False,
                "anti_whale_modifiable": False
            }
            
            # Check token basic info for red flags
            token_liquidity = token.get("liquidity", 0)
            token_age_hours = token.get("age_hours", 0)
            
            # Check for potential scam patterns
            token_name = token.get("name", "").lower()
            token_symbol = token.get("symbol", "").lower()
            
            # Check for copycat names
            is_copycat = any(legit in token_name or legit in token_symbol for legit in 
                          ["bitcoin", "ethereum", "solana", "binance", "cardano", "ripple"])
            
            # Check for high owner concentration based on DEX data
            if token_liquidity < 5000:
                security_info["has_high_risk"] = True
                security_info["owner_percent"] = 90  # Assumed high concentration with low liquidity
            
            # Get additional data from SolScan if available
            if SOLSCAN_API_KEY:
                solscan_info = await self._get_solscan_security_info(token_address)
                if solscan_info:
                    # Update with SolScan data
                    security_info.update(solscan_info)
            
            # Final risk assessment
            if is_copycat:
                security_info["has_high_risk"] = True
            
            return security_info
            
        except Exception as e:
            logger.error(f"Error in fallback verification: {e}")
            return {
                "is_honeypot": False,
                "has_high_risk": True,  # Mark as high risk if we can't verify
                "owner_percent": 100,  # Assume worst case
                "is_open_source": False,
                "is_tradable": True,
                "can_mint": False,
                "has_blacklist": False,
                "anti_whale_modifiable": False
            }
    
    async def _get_solscan_security_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get security info from SolScan API.
        
        Args:
            token_address: Token contract address
            
        Returns:
            Security information dictionary or None on failure
        """
        if not SOLSCAN_API_KEY:
            return None
        
        try:
            # Get token holders from SolScan
            holders_data = await self._fetch_solscan_token_holders(token_address)
            
            if not holders_data or not isinstance(holders_data, list) or len(holders_data) == 0:
                return None
            
            # Calculate owner concentration
            total_supply = 0
            holder_amounts = []
            
            for holder in holders_data:
                amount = float(holder.get("amount", 0))
                holder_amounts.append(amount)
                total_supply += amount
            
            if total_supply <= 0 or len(holder_amounts) == 0:
                return None
            
            # Sort holder amounts in descending order
            holder_amounts.sort(reverse=True)
            
            # Calculate top holder percentage
            top_holder_amount = holder_amounts[0]
            owner_percent = (top_holder_amount / total_supply) * 100
            
            # Check if it's a honeypot based on holder distribution
            is_honeypot = False
            has_high_risk = False
            
            if owner_percent > 80:
                has_high_risk = True
                
                # Check if it might be a honeypot
                if owner_percent > 95:
                    is_honeypot = True
            
            return {
                "owner_percent": owner_percent,
                "is_honeypot": is_honeypot,
                "has_high_risk": has_high_risk
            }
            
        except Exception as e:
            logger.error(f"Error getting SolScan security info: {e}")
            return None
    
    async def _fetch_solscan_token_holders(self, token_address: str) -> Optional[List[Dict[str, Any]]]:
        """
        Fetch token holders from SolScan API.
        
        Args:
            token_address: Token contract address
            
        Returns:
            List of token holders or None on failure
        """
        url = f"https://api.solscan.io/token/holders?token={token_address}&limit=10"
        headers = {
            "Accept": "application/json"
        }
        
        if SOLSCAN_API_KEY:
            headers["Authorization"] = f"Bearer {SOLSCAN_API_KEY}"
        
        try:
            async with self.session.get(url, headers=headers) as response:
                if response.status != 200:
                    logger.error(f"Error from SolScan API: {response.status}")
                    return None
                
                data = await response.json()
                return data.get("data", [])
                
        except Exception as e:
            logger.error(f"Error fetching SolScan token holders: {e}")
            return None
    
    def _open_circuit_breaker(self):
        """Open the circuit breaker"""
        self.circuit_open = True
        self.circuit_open_time = time.time()
        logger.warning(f"Circuit breaker opened for security verification for {self.circuit_reset_timeout}s")
    
    def _get_from_cache(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get a value from the cache if it exists and is not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            timestamp, value = self.cache[key]
            if time.time() - timestamp < self.cache_ttl:
                return value
        return None
    
    def _add_to_cache(self, key: str, value: Dict[str, Any]):
        """
        Add a value to the cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        self.cache[key] = (time.time(), value)

# Test function
async def test_verifier():
    """Test the enhanced security verifier"""
    # Create verifier
    verifier = EnhancedSecurityVerifier()
    
    # Initialize session
    await verifier.ensure_session()
    
    try:
        # Test tokens
        test_tokens = [
            {
                "address": "So11111111111111111111111111111111111111112",
                "name": "Solana",
                "symbol": "SOL"
            },
            {
                "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
                "name": "Bonk",
                "symbol": "BONK"
            }
        ]
        
        # Verify tokens
        results = await verifier.verify_tokens(test_tokens)
        
        # Print results
        print(f"Passed: {len(results['passed'])}")
        for token in results['passed']:
            print(f"  {token['symbol']}: {token.get('security_info', {})}")
        
        print(f"Rejected: {len(results['rejected'])}")
        for token in results['rejected']:
            print(f"  {token['symbol']}: {token.get('rejection_reason', 'Unknown')}")
    
    finally:
        # Close session
        await verifier.close()
        
        # Save cache
        verifier.save_cache()

if __name__ == "__main__":
    asyncio.run(test_verifier())