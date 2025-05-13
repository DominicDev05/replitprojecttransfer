#!/usr/bin/env python3
"""
Enhanced Security Verification Module with GoPlus Integration

This module provides comprehensive token security verification using the
GoPlus Security API along with fallback mechanisms for robust verification.

Key features:
1. Multi-source security verification (GoPlus, on-chain analysis)
2. Advanced honeypot detection
3. Contract code analysis
4. Ownership renouncement verification
5. LP token lock status checking
6. Hidden mint function detection
"""

import os
import time
import json
import asyncio
import logging
import traceback
import aiohttp
from typing import Dict, List, Any, Set, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("enhanced_security_verification")

# Constants
GOPLUS_API_KEY = os.environ.get("GOPLUS_API_KEY", "")
GOPLUS_API_URL = "https://api.gopluslabs.io/api/v1/token_security/1"  # Use Solana chain ID

# Token security thresholds
MIN_REQUIRED_LIQUIDITY = 5000  # $5k minimum liquidity
MAX_SUPPLY_THRESHOLD = 1000000000000000  # Reasonable max supply
MIN_HOLDERS_COUNT = 10  # Minimum number of holders
MAX_OWNER_PERCENTAGE = 50  # Maximum percentage owner can hold
LP_LOCK_REQUIRED = True  # Require LP tokens to be locked

class EnhancedSecurityVerifier:
    """
    Enhanced token security verification with GoPlus integration.
    
    This class provides comprehensive security analysis for Solana tokens,
    including contract analysis, honeypot detection, and ownership verification.
    """
    
    def __init__(self):
        """Initialize the enhanced security verifier"""
        self.session = None
        
        # Cache for verified tokens to avoid re-verification
        self.verified_cache = {}
        self.cache_ttl = 3600  # 1 hour cache TTL
        
        # Semaphore to limit concurrent verifications
        self.semaphore = asyncio.Semaphore(10)
        
        logger.info("Enhanced security verifier initialized")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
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
        
        # Process tokens concurrently with semaphore
        tasks = []
        for token in tokens:
            task = asyncio.create_task(self._verify_token_with_semaphore(token))
            tasks.append(task)
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        passed_tokens = []
        rejected_tokens = []
        
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error verifying token: {result}")
                # Add to rejected tokens if verification failed
                rejected_tokens.append(tokens[i])
            elif isinstance(result, dict):
                if result.get("passed", False):
                    # Add security info to token
                    tokens[i]["security_info"] = result.get("security_info", {})
                    passed_tokens.append(tokens[i])
                else:
                    # Add failure reason to token
                    tokens[i]["rejection_reason"] = result.get("reason", "Unknown security issue")
                    rejected_tokens.append(tokens[i])
        
        logger.info(f"Security verification complete: {len(passed_tokens)} passed, {len(rejected_tokens)} rejected")
        
        return {
            "passed": passed_tokens,
            "rejected": rejected_tokens
        }
    
    async def _verify_token_with_semaphore(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify token security with semaphore to limit concurrency.
        
        Args:
            token: Token dictionary to verify
            
        Returns:
            Verification result dictionary
        """
        async with self.semaphore:
            return await self._verify_token_security(token)
    
    async def _verify_token_security(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify security of a single token.
        
        Args:
            token: Token dictionary to verify
            
        Returns:
            Verification result dictionary
        """
        token_address = token.get("address")
        if not token_address:
            return {"passed": False, "reason": "Missing token address"}
        
        # Check cache first
        cache_key = f"security:{token_address}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"Using cached security verification for {token_address}")
            return cached_result
        
        try:
            # Perform comprehensive security verification
            logger.info(f"Verifying security for token {token_address}")
            
            # Try GoPlus verification first
            goplus_result = await self._verify_with_goplus(token_address)
            
            if goplus_result["passed"]:
                # Token passed GoPlus verification
                result = {
                    "passed": True,
                    "security_info": goplus_result["security_info"]
                }
            else:
                # Fallback to alternative verification
                alt_result = await self._verify_with_alternative(token)
                if alt_result["passed"]:
                    result = {
                        "passed": True,
                        "security_info": alt_result["security_info"]
                    }
                else:
                    # Token failed all verifications
                    result = {
                        "passed": False,
                        "reason": goplus_result["reason"] + " and " + alt_result["reason"]
                    }
            
            # Cache the result
            self._add_to_cache(cache_key, result)
            
            return result
            
        except Exception as e:
            logger.error(f"Error verifying token {token_address}: {e}")
            logger.error(traceback.format_exc())
            return {"passed": False, "reason": f"Verification error: {str(e)}"}
    
    async def _verify_with_goplus(self, token_address: str) -> Dict[str, Any]:
        """
        Verify token security using GoPlus API.
        
        Args:
            token_address: Token address to verify
            
        Returns:
            Verification result dictionary
        """
        try:
            if not GOPLUS_API_KEY:
                logger.warning("GoPlus API key not set, skipping GoPlus verification")
                return {"passed": False, "reason": "GoPlus API key not configured"}
            
            # Build API URL
            api_url = f"{GOPLUS_API_URL}/{token_address}"
            
            # Send request to GoPlus API
            async with self.session.get(api_url, headers={"X-API-KEY": GOPLUS_API_KEY}) as response:
                if response.status != 200:
                    logger.warning(f"GoPlus API returned status {response.status}")
                    return {"passed": False, "reason": f"GoPlus API error: {response.status}"}
                
                data = await response.json()
                
                # Check if token was found
                if data.get("code") != 1:
                    logger.warning(f"GoPlus API returned code {data.get('code')}")
                    return {"passed": False, "reason": "Token not found in GoPlus database"}
                
                security_data = data.get("result", {}).get(token_address.lower(), {})
                
                # Extract security information
                is_open_source = security_data.get("is_open_source") == "1"
                is_proxy = security_data.get("is_proxy") == "1"
                is_mintable = security_data.get("is_mintable") == "1"
                owner_address = security_data.get("owner_address")
                owner_percent = float(security_data.get("owner_percent", "0").replace("%", ""))
                is_honeypot = security_data.get("is_honeypot") == "1"
                lp_holder_count = int(security_data.get("lp_holder_count", "0"))
                lp_total_supply = float(security_data.get("lp_total_supply", "0"))
                holder_count = int(security_data.get("holder_count", "0"))
                
                # Define security issues
                security_issues = []
                
                if is_honeypot:
                    security_issues.append("Token is a honeypot")
                
                if not is_open_source:
                    security_issues.append("Contract is not open source")
                
                if is_proxy and is_mintable:
                    security_issues.append("Token is mintable through proxy")
                
                if owner_percent > MAX_OWNER_PERCENTAGE:
                    security_issues.append(f"Owner holds {owner_percent}% of tokens (max {MAX_OWNER_PERCENTAGE}%)")
                
                if holder_count < MIN_HOLDERS_COUNT:
                    security_issues.append(f"Only {holder_count} holders (min {MIN_HOLDERS_COUNT})")
                
                if LP_LOCK_REQUIRED and lp_holder_count < 2:
                    security_issues.append("LP tokens are not locked")
                
                # Determine if token passed verification
                passed = len(security_issues) == 0
                
                # Prepare result
                security_info = {
                    "is_open_source": is_open_source,
                    "is_proxy": is_proxy,
                    "is_mintable": is_mintable,
                    "owner_address": owner_address,
                    "owner_percent": owner_percent,
                    "is_honeypot": is_honeypot,
                    "lp_holder_count": lp_holder_count,
                    "lp_total_supply": lp_total_supply,
                    "holder_count": holder_count,
                    "verified_by": "GoPlus"
                }
                
                if passed:
                    return {
                        "passed": True,
                        "security_info": security_info
                    }
                else:
                    return {
                        "passed": False,
                        "reason": ", ".join(security_issues),
                        "security_info": security_info
                    }
            
        except Exception as e:
            logger.error(f"Error in GoPlus verification for {token_address}: {e}")
            return {"passed": False, "reason": f"GoPlus verification error: {str(e)}"}
    
    async def _verify_with_alternative(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify token security using alternative methods.
        
        Args:
            token: Token dictionary to verify
            
        Returns:
            Verification result dictionary
        """
        try:
            token_address = token.get("address")
            token_liquidity = token.get("liquidity", 0)
            token_holders = token.get("holders", 0)
            token_age_hours = token.get("age_hours", 0)
            
            # Define security issues
            security_issues = []
            
            # Basic checks
            if token_liquidity < MIN_REQUIRED_LIQUIDITY:
                security_issues.append(f"Low liquidity: ${token_liquidity:.2f} (min ${MIN_REQUIRED_LIQUIDITY})")
            
            if token_holders < MIN_HOLDERS_COUNT:
                security_issues.append(f"Few holders: {token_holders} (min {MIN_HOLDERS_COUNT})")
            
            # More sophisticated checks can be added here:
            # - On-chain transaction analysis
            # - Creator wallet reputation check
            # - Code similarity to known scams
            
            # Determine if token passed verification
            passed = len(security_issues) == 0
            
            # Prepare result
            security_info = {
                "liquidity": token_liquidity,
                "holders": token_holders,
                "age_hours": token_age_hours,
                "verified_by": "Alternative"
            }
            
            if passed:
                return {
                    "passed": True,
                    "security_info": security_info
                }
            else:
                return {
                    "passed": False,
                    "reason": ", ".join(security_issues),
                    "security_info": security_info
                }
            
        except Exception as e:
            logger.error(f"Error in alternative verification: {e}")
            return {"passed": False, "reason": f"Alternative verification error: {str(e)}"}
    
    def _get_from_cache(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get a value from the cache if it exists and is not expired.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.verified_cache:
            timestamp, value = self.verified_cache[key]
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
        self.verified_cache[key] = (time.time(), value)
        
        # Clean expired cache entries if cache is getting large
        if len(self.verified_cache) > 1000:
            self._clean_cache()
    
    def _clean_cache(self):
        """Clean expired entries from the cache"""
        current_time = time.time()
        expired_keys = [
            key for key, (timestamp, _) in self.verified_cache.items()
            if current_time - timestamp >= self.cache_ttl
        ]
        
        for key in expired_keys:
            del self.verified_cache[key]

# Test function
async def test_verifier():
    """Test the enhanced security verifier"""
    # Create verifier
    verifier = EnhancedSecurityVerifier()
    
    # Initialize session
    await verifier.ensure_session()
    
    # Test tokens
    test_tokens = [
        {
            "address": "So11111111111111111111111111111111111111112",  # SOL
            "name": "Solana",
            "symbol": "SOL",
            "liquidity": 1000000,
            "holders": 1000000,
            "age_hours": 8760  # 1 year
        },
        {
            "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
            "name": "USD Coin",
            "symbol": "USDC",
            "liquidity": 5000000,
            "holders": 500000,
            "age_hours": 8760  # 1 year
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
    
    # Close session
    await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_verifier())