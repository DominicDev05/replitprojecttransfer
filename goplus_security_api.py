"""
GoPlus Security API Integration

This module provides functionality to verify token security using the GoPlus Security API,
which specializes in comprehensive token security checks including contract risk analysis,
hidden ownership verification, and memecoin-specific risk patterns.

Documentation: https://docs.gopluslabs.io/
"""

import os
import json
import logging
import aiohttp
import asyncio
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("goplus_security.log")
    ]
)
logger = logging.getLogger("goplus_security")

class GoPlusSecurityAPI:
    """
    Client for the GoPlus Security API for token risk assessment
    """
    
    # GoPlus API base URLs and endpoints
    BASE_URL = "https://api.gopluslabs.io/api/v1"
    PUBLIC_BASE_URL = "https://api.gopluslabs.io/api/v1/token_security/solana" # Public API endpoint that doesn't require auth
    
    def __init__(self):
        """Initialize the GoPlus Security API client"""
        self.auth_token = os.environ.get("GOPLUS_AUTH_TOKEN", "")
        self.session = None
        self.cache = {}  # Simple memory cache
        self.cache_ttl = 900  # 15 minutes cache TTL
        
        # Chain ID for Solana (from GoPlus documentation)
        self.solana_chain_id = "solana"
        
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure an active HTTP session exists
        
        Returns:
            An active aiohttp ClientSession
        """
        if self.session is None or self.session.closed:
            headers = {
                "User-Agent": "SolanaTokenDiscovery/1.0"
            }
            
            # Add auth token if available
            if self.auth_token:
                headers["Authorization"] = f"Bearer {self.auth_token}"
                
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers=headers
            )
        return self.session
    
    async def close(self):
        """Close the HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    def _get_cache_key(self, token_address: str) -> str:
        """Generate a cache key for a token address"""
        return f"goplus_security:{token_address}"
    
    def _get_from_cache(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get cached security data for a token address
        
        Args:
            token_address: The token address
            
        Returns:
            Cached security data or None if not in cache or expired
        """
        cache_key = self._get_cache_key(token_address)
        if cache_key in self.cache:
            timestamp, data = self.cache[cache_key]
            if (datetime.now() - timestamp).total_seconds() < self.cache_ttl:
                return data
        return None
    
    def _save_to_cache(self, token_address: str, data: Dict[str, Any]):
        """
        Save security data to cache
        
        Args:
            token_address: The token address
            data: The security data to cache
        """
        cache_key = self._get_cache_key(token_address)
        self.cache[cache_key] = (datetime.now(), data)
        
    async def verify_token_security(self, token_address: str) -> Dict[str, Any]:
        """
        Verify a token's security using the GoPlus API
        
        Args:
            token_address: The Solana token address (mint)
            
        Returns:
            Dictionary containing security verification results
        """
        # Check cache first
        cached_data = self._get_from_cache(token_address)
        if cached_data:
            logger.info(f"Using cached security data for {token_address}")
            return cached_data
        
        # Prepare standardized response format
        security_data = {
            "token_address": token_address,
            "verified_at": datetime.now().isoformat(),
            "is_mintable": True,  # Default to true (high risk) until proven otherwise
            "top_holder_percentage": 0,
            "is_frozen": False, 
            "has_liquidity_lock": False,
            "issues": [],
            "security_score": 0,
            "risk_level": 5,  # Default to highest risk
            "passed": False,
            "error": None,
            "details": {}
        }
        
        try:
            session = await self.ensure_session()
            
            # Use the public API that doesn't require authentication
            url = f"{self.PUBLIC_BASE_URL}"
            
            # Make the API request with addresses as query parameter (public API format)
            params = {"addresses": token_address}
            
            # Make the API request
            async with session.get(url, params=params) as response:
                if response.status != 200:
                    error_message = f"GoPlus API error: Status {response.status}"
                    try:
                        error_data = await response.json()
                        error_message += f" - {error_data.get('message', 'Unknown error')}"
                    except:
                        error_message += f" - {await response.text()}"
                    
                    logger.error(error_message)
                    security_data["error"] = error_message
                    return security_data
                
                # Get the response text first for debugging
                response_text = await response.text()
                
                try:
                    result = json.loads(response_text)
                    
                    # Debug log the raw response
                    logger.debug(f"Raw API response: {response_text[:200]}...")
                    
                    # Public API format has different structure than authenticated API
                    # Handling both possible response formats
                    if "result" in result and isinstance(result["result"], dict):
                        # Authenticated API format
                        token_data = result.get("result", {}).get(token_address, {})
                    elif "data" in result:
                        # Some APIs return data at the top level
                        token_data = result.get("data", {})
                    else:
                        # Try top level
                        token_data = result
                    
                    if not token_data or token_data == {}:
                        security_data["error"] = f"No data returned from GoPlus API: {response_text[:100]}..."
                        return security_data
                
                except Exception as e:
                    error_msg = f"Error parsing GoPlus API response: {str(e)}, Response: {response_text[:100]}..."
                    logger.error(error_msg)
                    security_data["error"] = error_msg
                    return security_data
                
                # Store all raw details
                security_data["details"] = token_data
                
                # Extract and normalize security data
                self._extract_security_data(token_data, security_data)
                
                # Save to cache
                self._save_to_cache(token_address, security_data)
                
                return security_data
                
        except Exception as e:
            error_message = f"Error verifying token security: {str(e)}"
            logger.error(error_message)
            security_data["error"] = error_message
            return security_data
    
    def _extract_security_data(self, token_data: Dict[str, Any], security_data: Dict[str, Any]):
        """
        Extract and normalize security data from GoPlus API response
        
        Args:
            token_data: Raw token data from GoPlus API
            security_data: Security data object to populate
        """
        # Extract basic token info (if available)
        security_data["name"] = token_data.get("token_name", "Unknown")
        security_data["symbol"] = token_data.get("token_symbol", "Unknown")
        
        # Check if token is mintable
        is_mintable = token_data.get("mint", {}).get("is_mintable", "1") == "1"
        security_data["is_mintable"] = is_mintable
        if is_mintable:
            security_data["issues"].append("Token is mintable")
        
        # Check if token supply is centralized (holders)
        holder_data = token_data.get("holder_count", {})
        if holder_data:
            top_holders = token_data.get("holder", [])
            if top_holders and len(top_holders) > 0:
                # Extract top holder percentage
                top_holder_pct = float(top_holders[0].get("percent", "0").replace("%", ""))
                security_data["top_holder_percentage"] = top_holder_pct
                
                if top_holder_pct >= 35:
                    security_data["issues"].append(f"Top holder owns {top_holder_pct}%")
        
        # Check if token is frozen
        is_frozen = token_data.get("is_frozen", "0") == "1"
        security_data["is_frozen"] = is_frozen
        if is_frozen:
            security_data["issues"].append("Token is frozen")
            
        # Check if liquidity is locked
        liquidity_info = token_data.get("lp_holders", [])
        has_liq_lock = False
        
        # Check for known liquidity lockers in the LP holders
        for holder in liquidity_info:
            holder_tag = holder.get("tag", "").lower()
            # Look for lock indicators in the tag
            if "lock" in holder_tag or "locker" in holder_tag:
                has_liq_lock = True
                break
        
        security_data["has_liquidity_lock"] = has_liq_lock
        if not has_liq_lock:
            security_data["issues"].append("No liquidity lock detected")
            
        # Check for honeypot
        is_honeypot = token_data.get("is_honeypot", "0") == "1"
        if is_honeypot:
            security_data["issues"].append("Token is likely a honeypot")
            
        # Check for proxy contract (could hide malicious code)
        is_proxy = token_data.get("is_proxy", "0") == "1"
        if is_proxy:
            security_data["issues"].append("Token uses proxy contract (possible hidden code)")
            
        # Calculate security score based on various factors
        security_score = 100
        
        # Critical risk factors
        if is_mintable:
            security_score -= 30
            
        if security_data["top_holder_percentage"] >= 50:
            security_score -= 30
        elif security_data["top_holder_percentage"] >= 35:
            security_score -= 20
            
        if is_frozen:
            security_score -= 20
            
        if not has_liq_lock:
            security_score -= 20
            
        if is_honeypot:
            security_score -= 50
            
        if is_proxy:
            security_score -= 15
            
        # Cap security score at 0
        security_score = max(0, security_score)
        security_data["security_score"] = security_score
        
        # Determine risk level based on security score
        if security_score >= 80:
            security_data["risk_level"] = 1  # Very low risk
        elif security_score >= 60:
            security_data["risk_level"] = 2  # Low risk
        elif security_score >= 40:
            security_data["risk_level"] = 3  # Medium risk
        elif security_score >= 20:
            security_data["risk_level"] = 4  # High risk
        else:
            security_data["risk_level"] = 5  # Very high risk
            
        # Token passes verification if it has an acceptable risk level (3 or below)
        # This is more lenient than before since we have better granularity
        security_data["passed"] = security_data["risk_level"] <= 3
        
    async def batch_verify_tokens(self, token_addresses: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Verify multiple tokens in batch
        
        Args:
            token_addresses: List of token addresses to verify
            
        Returns:
            Dictionary mapping token addresses to their security data
        """
        # GoPlus API supports batch requests, but we'll implement with rate limiting
        results = {}
        
        # Process in batches of 5 to avoid rate limits
        batch_size = 5
        for i in range(0, len(token_addresses), batch_size):
            batch = token_addresses[i:i+batch_size]
            tasks = [self.verify_token_security(addr) for addr in batch]
            batch_results = await asyncio.gather(*tasks)
            
            for addr, result in zip(batch, batch_results):
                results[addr] = result
                
            # Respect rate limits (5 requests per second is common)
            if i + batch_size < len(token_addresses):
                await asyncio.sleep(1)
                
        return results

async def test_goplus_api():
    """Test the GoPlus Security API implementation with a known token"""
    # Example Solana token address (BONK)
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    api = GoPlusSecurityAPI()
    try:
        print(f"Testing GoPlus Security API with token: {token_address}")
        result = await api.verify_token_security(token_address)
        print(json.dumps(result, indent=2))
    finally:
        await api.close()

if __name__ == "__main__":
    asyncio.run(test_goplus_api())