#!/usr/bin/env python3
"""
Solana Tracker Risk Score API Integration

This module uses Solana Tracker's native Risk Score API for fast, 
comprehensive token security verification.
"""

import os
import json
import logging
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("solana_risk_api")

class SolanaTrackerRiskAPI:
    """
    Fast token security verification using Solana Tracker's Risk Score API
    """
    
    def __init__(self):
        """Initialize the Risk API client"""
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        self.base_url = "https://data.solanatracker.io"
        self.session = None
        
        # Cache for risk results
        self.cache = {}
        self.cache_file = "risk_api_cache.json"
        self.cache_expiry = 3600 * 1  # 1 hour for risk data
        
        # Risk scoring thresholds
        self.max_risk_score = 7.0  # Maximum allowed risk score (1-10)
        
        self._load_cache()
        logger.info("Solana Tracker Risk API initialized")
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded {len(self.cache)} items from Risk API cache")
        except Exception as e:
            logger.warning(f"Could not load cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f, indent=2)
        except Exception as e:
            logger.warning(f"Could not save cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired"""
        if key in self.cache:
            cached_data = self.cache[key]
            if cached_data.get('timestamp', 0) + self.cache_expiry > asyncio.get_event_loop().time():
                return cached_data.get('data')
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """Add value to cache with timestamp"""
        self.cache[key] = {
            'data': value,
            'timestamp': asyncio.get_event_loop().time()
        }
        self._save_cache()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def get_token_risk_score(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token risk score using Solana Tracker's Risk API
        
        Args:
            token_address: Token address to analyze
            
        Returns:
            Risk data or None on failure
        """
        # Check cache first
        cache_key = f"risk_{token_address}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"Using cached risk data for {token_address}")
            return cached_result
        
        try:
            await self.ensure_session()
            
            # Get token data with risk score (single API call)
            headers = {"x-api-key": self.api_key}
            url = f"{self.base_url}/tokens/{token_address}"
            
            # Add timeout for fast processing
            timeout = aiohttp.ClientTimeout(total=8)  # 8 second timeout
            async with self.session.get(url, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    token_data = await response.json()
                    logger.info(f"Got risk data for {token_address}")
                    
                    # Cache the result
                    self._add_to_cache(cache_key, token_data)
                    return token_data
                else:
                    logger.error(f"Failed to get risk data: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error getting risk data for {token_address}: {e}")
            return None
    
    def extract_risk_factors(self, token_data: Dict[str, Any]) -> Tuple[float, List[str]]:
        """
        Extract risk score and factors from token data
        
        Args:
            token_data: Token data from Solana Tracker
            
        Returns:
            Tuple of (risk_score, risk_factors)
        """
        try:
            risk_info = token_data.get('risk', {})
            
            # Get risk score (1-10 scale)
            risk_score = risk_info.get('score', 5.0)
            
            # Extract risk factors
            risk_factors = []
            risks = risk_info.get('risks', [])
            
            for risk in risks:
                risk_name = risk.get('name', 'Unknown risk')
                risk_level = risk.get('level', 'unknown')
                risk_factors.append(f"{risk_name} ({risk_level})")
            
            # Check if rugged
            if risk_info.get('rugged', False):
                risk_score = 10.0
                risk_factors.append("Token is rugged")
            
            return float(risk_score), risk_factors
            
        except Exception as e:
            logger.error(f"Error extracting risk factors: {e}")
            return 10.0, ["Analysis error"]
    
    async def verify_token_safety(self, token_address: str, 
                                  max_risk_score: float = None) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify if a token is safe based on Solana Tracker Risk API
        
        Args:
            token_address: Token address to verify
            max_risk_score: Maximum allowed risk score (uses default if None)
            
        Returns:
            Tuple of (is_safe, details)
        """
        if max_risk_score is None:
            max_risk_score = self.max_risk_score
        
        # Get risk data
        token_data = await self.get_token_risk_score(token_address)
        if not token_data:
            return False, {
                'source': 'Solana Tracker Risk API',
                'risk_score': 10.0,
                'risk_factors': ['Failed to fetch risk data'],
                'is_safe': False
            }
        
        # Extract risk information
        risk_score, risk_factors = self.extract_risk_factors(token_data)
        is_safe = risk_score <= max_risk_score
        
        details = {
            'source': 'Solana Tracker Risk API',
            'risk_score': risk_score,
            'risk_factors': risk_factors,
            'is_safe': is_safe,
            'token_name': token_data.get('name', 'Unknown'),
            'market_cap': token_data.get('marketCap', {}).get('usd', 0),
            'liquidity': token_data.get('liquidity', {}).get('usd', 0),
            'analysis_timestamp': asyncio.get_event_loop().time()
        }
        
        logger.info(f"Risk API analysis for {token_address}: Risk={risk_score}/10, Safe={is_safe}")
        
        return is_safe, details

async def test_risk_api():
    """Test the Risk API"""
    risk_api = SolanaTrackerRiskAPI()
    
    # Test with a known token
    test_token = "DkdHUAX3VoHgimimajEDC2B2gG4KznuQeyTFC5812e9s"
    
    try:
        is_safe, details = await risk_api.verify_token_safety(test_token)
        print(f"\n🔍 Risk API Test Results:")
        print(f"Token: {test_token}")
        print(f"Safe: {is_safe}")
        print(f"Risk Score: {details['risk_score']}/10")
        print(f"Risk Factors: {details['risk_factors']}")
        
    finally:
        await risk_api.close()

if __name__ == "__main__":
    asyncio.run(test_risk_api())