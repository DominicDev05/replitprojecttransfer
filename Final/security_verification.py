"""
Security Verification Module

This module provides security verification for discovered tokens,
analyzing contract safety, mint authority status, and other risk factors.

Key features:
1. Contract verification status check
2. Mint authority renouncement verification
3. Holder distribution analysis
4. Smart money wallet interaction detection
5. Overall security score calculation
"""

import os
import time
import json
import logging
import asyncio
import aiohttp
from typing import List, Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/security_verification.log", mode="a"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("security_verification")

class SecurityVerification:
    """
    Security verification component that analyzes token safety.
    """
    
    def __init__(self):
        """Initialize the security verification component"""
        self.session = None
        self.cache = {}
        self.cache_file = "security_cache/security_verification.json"
        self.last_cache_save = 0
        self.cache_save_interval = 300  # 5 minutes
        
        # Solana Tracker API key from environment
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY", "")
        
        # Load cache if exists
        self._load_cache()
        
        logger.info("Initialized SecurityVerification")
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, "r") as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded security cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error loading security cache: {str(e)}")
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            
            with open(self.cache_file, "w") as f:
                json.dump(self.cache, f)
            self.last_cache_save = time.time()
            logger.info(f"Saved security cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error saving security cache: {str(e)}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            entry = self.cache[key]
            # Check if entry is expired (2 hours)
            if time.time() - entry["timestamp"] < 7200:
                return entry["data"]
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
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
        
        # Save cache periodically
        if time.time() - self.last_cache_save > self.cache_save_interval:
            self._save_cache()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def get_token_security(self, token_address: str) -> Dict[str, Any]:
        """
        Get security information for a token.
        
        Args:
            token_address: Token address
            
        Returns:
            Dictionary with security information
        """
        # Check cache
        cache_key = f"security:{token_address}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.debug(f"Using cached security data for {token_address}")
            return cached_result
        
        # Ensure we have a session
        await self.ensure_session()
        
        logger.info(f"Checking security for token {token_address}")
        
        # Call the Solana Tracker security API
        try:
            url = f"https://api.solanatracker.io/v1/token/risk-score"
            headers = {"x-api-key": self.api_key}
            params = {"address": token_address}
            
            async with self.session.get(url, headers=headers, params=params, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Process the response into a standard format
                    security_info = self._process_security_data(data, token_address)
                    
                    # Cache the result
                    self._add_to_cache(cache_key, security_info)
                    
                    return security_info
                else:
                    logger.error(f"API error: {response.status} - {await response.text()}")
                    # Return fallback security info on API error
                    return self._fallback_security_check(token_address)
        except Exception as e:
            logger.error(f"Error checking security: {str(e)}")
            # Return fallback security info on error
            return self._fallback_security_check(token_address)
    
    def _process_security_data(self, data: Dict[str, Any], token_address: str) -> Dict[str, Any]:
        """
        Process security data from API response.
        
        Args:
            data: API response data
            token_address: Token address
            
        Returns:
            Processed security information
        """
        # Extract data from API response
        risk_score = data.get("riskScore", 50)
        risk_level = data.get("riskLevel", "medium")
        
        # Extract specific security flags
        flags = data.get("flags", {})
        contract_verified = not flags.get("notVerifiedContract", True)
        mint_authority_renounced = not flags.get("hasTokenMintAuthority", True)
        holder_concentration = flags.get("hasHighHolderConcentration", False)
        smart_money_interactions = data.get("smartMoneyInteractions", 0)
        
        # Calculate overall security score (0-100)
        # Higher is safer
        security_score = 100 - risk_score
        
        # Determine if token passes security checks
        # Criteria can be adjusted as needed
        passes_security = (
            contract_verified and
            mint_authority_renounced and
            not holder_concentration and
            security_score >= 60
        )
        
        return {
            "address": token_address,
            "security_score": security_score,
            "risk_level": risk_level,
            "contract_verified": contract_verified,
            "mint_authority_renounced": mint_authority_renounced,
            "holder_concentration": holder_concentration,
            "smart_money_interactions": smart_money_interactions,
            "passes_security": passes_security,
            "verification_time": time.time(),
            "source": "solana_tracker_api"
        }
    
    def _fallback_security_check(self, token_address: str) -> Dict[str, Any]:
        """
        Perform fallback security check when API fails.
        
        Args:
            token_address: Token address
            
        Returns:
            Security information from fallback mechanism
        """
        logger.warning(f"Using fallback security check for {token_address}")
        
        # This is a simplified fallback check
        # In a real implementation, we might do some basic checks
        # or fetch from an alternative source
        
        # For now, we'll use some reasonable defaults
        # but mark the token as requiring further verification
        return {
            "address": token_address,
            "security_score": 50,
            "risk_level": "medium",
            "contract_verified": None,  # Unknown
            "mint_authority_renounced": None,  # Unknown
            "holder_concentration": None,  # Unknown
            "smart_money_interactions": 0,
            "passes_security": False,  # Default to failing if we can't verify
            "verification_time": time.time(),
            "source": "fallback",
            "needs_review": True  # Flag for manual review
        }
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Verify security of multiple tokens.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Dictionary with 'passed' and 'rejected' token lists
        """
        result = {
            "passed": [],
            "rejected": []
        }
        
        if not tokens:
            logger.info("No tokens to verify")
            return result
        
        logger.info(f"Verifying security for {len(tokens)} tokens")
        
        for token in tokens:
            try:
                token_address = token.get("address")
                if not token_address:
                    logger.warning(f"Token missing address, skipping: {token}")
                    continue
                
                # Get security data
                security_data = await self.get_token_security(token_address)
                
                # Add security data to token
                token_with_security = {**token, "security": security_data}
                
                # Check if token passes security
                if security_data.get("passes_security", False):
                    logger.info(f"Token {token.get('symbol')} PASSED security checks with score {security_data.get('security_score')}")
                    result["passed"].append(token_with_security)
                else:
                    logger.info(f"Token {token.get('symbol')} FAILED security checks with score {security_data.get('security_score')}")
                    result["rejected"].append(token_with_security)
            
            except Exception as e:
                logger.error(f"Error verifying token {token.get('symbol', '')}: {str(e)}")
                # Add to rejected list on error
                token["security_error"] = str(e)
                result["rejected"].append(token)
        
        logger.info(f"Security verification complete: {len(result['passed'])} passed, {len(result['rejected'])} rejected")
        return result

async def test_security_verification():
    """Test the security verification system"""
    verifier = SecurityVerification()
    
    # Sample token from DexScreener search for "NO"
    sample_tokens = [
        {
            "address": "4AJ2XcJft9zqAuoGtvPkH9hzhz4NSKEjZ2EKH7XBj6PC",  # NO token
            "name": "Nocturne",
            "symbol": "NO",
            "market_cap": 5000000,
            "price": 0.12,
            "volume_5m": 5000,
            "created_at": time.time() - 3600 * 24,  # 1 day old
            "discovered_at": time.time(),
            "liquidity_usd": 200000,
            "dex": "raydium",
            "discovery_keyword": "NO"
        }
    ]
    
    result = await verifier.verify_tokens(sample_tokens)
    
    logger.info("Security verification test results:")
    logger.info(f"Passed: {len(result['passed'])}")
    for token in result["passed"]:
        logger.info(f"  {token.get('symbol')} - Score: {token.get('security', {}).get('security_score')}")
        
    logger.info(f"Rejected: {len(result['rejected'])}")
    for token in result["rejected"]:
        logger.info(f"  {token.get('symbol')} - Score: {token.get('security', {}).get('security_score')}")
    
    await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_security_verification())