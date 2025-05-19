"""
Enhanced Security Verification

This module provides enhanced security checks for early-stage tokens,
using Solana Tracker API to verify token safety and detect potential risks.
"""

import os
import json
import time
import logging
import aiohttp
import asyncio
from typing import Dict, List, Any, Tuple, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("enhanced_security")

# Cache directory
CACHE_DIR = "security_cache"
os.makedirs(CACHE_DIR, exist_ok=True)
CACHE_FILE = os.path.join(CACHE_DIR, "security_results.json")

# Solana Tracker API settings
SOLANA_TRACKER_API_KEY = os.environ.get('SOLANA_TRACKER_API_KEY')
SOLANA_TRACKER_BASE_URL = "https://app.solanatracker.io/api/v1"

# Risk thresholds
RISK_THRESHOLDS = {
    "high_risk": 75,     # Score above this is high risk
    "medium_risk": 50,   # Score above this is medium risk
    "low_risk": 30,      # Score above this is low risk
    "safe": 0            # Score above this is considered safe
}

class EnhancedSecurityVerifier:
    """Enhanced security verification for early-stage tokens."""
    
    def __init__(self):
        """Initialize the security verification."""
        self.session = None
        self.cache = self._load_cache()
        self.rate_limit_delay = 1.1  # seconds between requests (respects 1 req/sec limit)
        self.last_request_time = 0
        
    def _load_cache(self) -> Dict:
        """Load cache from file."""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            return {}
            
    def _save_cache(self) -> None:
        """Save cache to file."""
        try:
            with open(CACHE_FILE, 'w') as f:
                json.dump(self.cache, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
            
    def _get_cached_result(self, token_address: str) -> Optional[Dict]:
        """Get cached security result."""
        if token_address in self.cache:
            cached = self.cache[token_address]
            # Check if cache is fresh (less than 6 hours old)
            if time.time() - cached.get("timestamp", 0) < 6 * 3600:
                return cached.get("data")
        return None
        
    def _add_to_cache(self, token_address: str, result: Dict) -> None:
        """Add result to cache."""
        self.cache[token_address] = {
            "timestamp": time.time(),
            "data": result
        }
        self._save_cache()
        
    async def ensure_session(self) -> None:
        """Ensure we have an active session."""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            
    async def close(self) -> None:
        """Close the session."""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def _respect_rate_limit(self) -> None:
        """Respect rate limits by adding delay between requests."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - elapsed)
        self.last_request_time = time.time()
            
    async def _make_api_request(self, endpoint: str, params: Dict[str, Any] = None) -> Optional[Dict]:
        """Make request to Solana Tracker API."""
        if not SOLANA_TRACKER_API_KEY:
            logger.error("Solana Tracker API key not found. Please set SOLANA_TRACKER_API_KEY environment variable.")
            return None
            
        if params is None:
            params = {}
            
        await self.ensure_session()
        await self._respect_rate_limit()  # Respect rate limits
        
        headers = {
            "x-api-key": SOLANA_TRACKER_API_KEY
        }
        
        url = f"{SOLANA_TRACKER_BASE_URL}/{endpoint}"
        
        try:
            async with self.session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    return await response.json()
                elif response.status == 429:
                    logger.warning("Rate limit exceeded. Increasing delay.")
                    self.rate_limit_delay *= 1.5  # Increase delay on rate limit
                    await asyncio.sleep(2)  # Wait before retry
                    return await self._make_api_request(endpoint, params)  # Retry
                else:
                    logger.error(f"API request failed with status {response.status}: {await response.text()}")
                    return None
        except Exception as e:
            logger.error(f"Error making API request: {e}")
            return None
            
    async def get_token_risk_score(self, token_address: str) -> Optional[Dict]:
        """
        Get token risk score from Solana Tracker API.
        
        Args:
            token_address: Token address to check
            
        Returns:
            Token risk data or None on failure
        """
        # Check cache first
        cached = self._get_cached_result(token_address)
        if cached:
            logger.info(f"Using cached risk score for {token_address}")
            return cached
            
        logger.info(f"Fetching risk score for token {token_address}")
        
        result = await self._make_api_request("token/risk-score", {"address": token_address})
        
        if result and "data" in result:
            # Cache result
            self._add_to_cache(token_address, result["data"])
            return result["data"]
            
        return None
        
    async def get_token_holders(self, token_address: str) -> Optional[Dict]:
        """
        Get token holder data from Solana Tracker API.
        
        Args:
            token_address: Token address to check
            
        Returns:
            Token holder data or None on failure
        """
        logger.info(f"Fetching holder data for token {token_address}")
        
        result = await self._make_api_request("token/holders", {"address": token_address})
        
        if result and "data" in result:
            return result["data"]
            
        return None
        
    async def get_token_metadata(self, token_address: str) -> Optional[Dict]:
        """
        Get token metadata from Solana Tracker API.
        
        Args:
            token_address: Token address to check
            
        Returns:
            Token metadata or None on failure
        """
        logger.info(f"Fetching metadata for token {token_address}")
        
        result = await self._make_api_request("token/metadata", {"address": token_address})
        
        if result and "data" in result:
            return result["data"]
            
        return None
            
    def _calculate_risk_level(self, risk_score: float) -> str:
        """
        Calculate risk level based on risk score.
        
        Args:
            risk_score: Risk score (0-100)
            
        Returns:
            Risk level (high, medium, low, safe)
        """
        if risk_score >= RISK_THRESHOLDS["high_risk"]:
            return "high"
        elif risk_score >= RISK_THRESHOLDS["medium_risk"]:
            return "medium"
        elif risk_score >= RISK_THRESHOLDS["low_risk"]:
            return "low"
        else:
            return "safe"
            
    async def _analyze_holder_concentration(self, token_address: str) -> Dict:
        """
        Analyze token holder concentration.
        
        Args:
            token_address: Token address to check
            
        Returns:
            Holder concentration analysis
        """
        holders = await self.get_token_holders(token_address)
        
        if not holders:
            return {
                "risk_level": "unknown",
                "reason": "Could not fetch holder data"
            }
            
        # Default values
        result = {
            "risk_level": "low",
            "top_holder_percentage": 0,
            "top5_percentage": 0,
            "top10_percentage": 0,
            "holder_count": len(holders),
            "reason": ""
        }
        
        if not holders:
            result["risk_level"] = "unknown"
            result["reason"] = "No holder data available"
            return result
            
        # Sort holders by percentage
        sorted_holders = sorted(holders, key=lambda h: h.get("percentage", 0), reverse=True)
        
        # Calculate percentages
        if sorted_holders:
            result["top_holder_percentage"] = sorted_holders[0].get("percentage", 0)
            
        top5_holders = sorted_holders[:5]
        result["top5_percentage"] = sum(h.get("percentage", 0) for h in top5_holders)
        
        top10_holders = sorted_holders[:10]
        result["top10_percentage"] = sum(h.get("percentage", 0) for h in top10_holders)
        
        # Analyze risk based on holder concentration
        if result["top_holder_percentage"] > 50:
            result["risk_level"] = "high"
            result["reason"] = f"Single holder owns {result['top_holder_percentage']:.1f}% of supply"
        elif result["top5_percentage"] > 80:
            result["risk_level"] = "medium"
            result["reason"] = f"Top 5 holders own {result['top5_percentage']:.1f}% of supply"
        elif result["top10_percentage"] > 90:
            result["risk_level"] = "low"
            result["reason"] = f"Top 10 holders own {result['top10_percentage']:.1f}% of supply"
        else:
            result["risk_level"] = "safe"
            result["reason"] = "Well-distributed token holder base"
            
        return result
        
    async def verify_token_security(self, token: Dict) -> Dict:
        """
        Verify token security and calculate risk level.
        
        Args:
            token: Token object with token data
            
        Returns:
            Token security analysis
        """
        token_address = token.get("address")
        
        if not token_address:
            return {
                "is_safe": False,
                "risk_level": "unknown",
                "reason": "No token address provided"
            }
            
        logger.info(f"Verifying security for token {token.get('symbol', token_address)}")
        
        # Get risk score
        risk_data = await self.get_token_risk_score(token_address)
        
        # Initialize result
        result = {
            "token_address": token_address,
            "symbol": token.get("symbol", ""),
            "name": token.get("name", ""),
            "is_verified": False,
            "risk_level": "unknown",
            "risk_score": None,
            "risk_factors": [],
            "holder_analysis": None,
            "metadata": None,
            "created_at": None,
            "timestamp": time.time()
        }
        
        # Get metadata in parallel
        metadata_task = asyncio.create_task(self.get_token_metadata(token_address))
        holder_task = asyncio.create_task(self._analyze_holder_concentration(token_address))
        
        if risk_data:
            risk_score = risk_data.get("riskScore", 0)
            result["risk_score"] = risk_score
            result["risk_level"] = self._calculate_risk_level(risk_score)
            
            # Extract risk factors
            for factor_name, factor_data in risk_data.get("riskFactors", {}).items():
                if factor_data.get("triggered", False):
                    result["risk_factors"].append({
                        "name": factor_name,
                        "description": factor_data.get("description", ""),
                        "severity": factor_data.get("severity", "")
                    })
            
            # Determine if token is verified and safe
            result["is_verified"] = True
            result["is_safe"] = result["risk_level"] in ["low", "safe"]
            
            # Add token creation time if available
            if "createdAt" in risk_data:
                result["created_at"] = risk_data["createdAt"]
                
        else:
            result["is_safe"] = False
            result["risk_level"] = "unknown"
            result["reason"] = "Could not fetch risk data"
            
        # Add holder and metadata analysis
        try:
            result["holder_analysis"] = await holder_task
            result["metadata"] = await metadata_task
        except Exception as e:
            logger.error(f"Error fetching additional data: {e}")
            
        logger.info(f"Security verification completed for {token.get('symbol', token_address)}: " +
                   f"{'SAFE' if result.get('is_safe', False) else 'UNSAFE'} " +
                   f"(Risk level: {result.get('risk_level', 'unknown')})")
        
        return result
        
    async def bulk_verify_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """
        Verify security for multiple tokens.
        
        Args:
            tokens: List of token objects
            
        Returns:
            List of security analysis results
        """
        results = []
        
        for token in tokens:
            try:
                result = await self.verify_token_security(token)
                results.append(result)
                
                # Brief delay to respect rate limits
                await asyncio.sleep(1.1)
                
            except Exception as e:
                logger.error(f"Error verifying token {token.get('symbol', token.get('address', 'unknown'))}: {e}")
                
        return results

async def test_verification():
    """Test security verification."""
    verifier = EnhancedSecurityVerifier()
    
    try:
        # Test token addresses (replace with actual tokens)
        tokens = [
            {"symbol": "BONK", "name": "Bonk", "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"},
            {"symbol": "WIF", "name": "dogwifhat", "address": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65QAQb"}
        ]
        
        # Verify tokens
        results = await verifier.bulk_verify_tokens(tokens)
        
        # Print results
        for result in results:
            print(f"Token: {result['symbol']} ({result['token_address']})")
            print(f"Risk Level: {result['risk_level']}")
            print(f"Risk Score: {result['risk_score']}")
            print(f"Is Safe: {result.get('is_safe', False)}")
            
            if result.get("risk_factors"):
                print("Risk Factors:")
                for factor in result["risk_factors"]:
                    print(f"  - {factor['name']}: {factor['description']} ({factor['severity']})")
                    
            if result.get("holder_analysis"):
                holder = result["holder_analysis"]
                print(f"Holder Analysis: {holder.get('risk_level', 'unknown')}")
                print(f"  - Top Holder: {holder.get('top_holder_percentage', 0):.1f}%")
                print(f"  - Top 5 Holders: {holder.get('top5_percentage', 0):.1f}%")
                print(f"  - Holder Count: {holder.get('holder_count', 0)}")
                
            print("-" * 50)
            
    finally:
        await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_verification())