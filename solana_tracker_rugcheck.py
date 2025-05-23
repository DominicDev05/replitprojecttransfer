#!/usr/bin/env python3
"""
Solana Tracker RugCheck Security Verification

This module provides token security verification using Solana Tracker's built-in
security data and RugCheck analysis.
"""

import os
import json
import logging
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("solana_rugcheck")

class SolanaTrackerRugCheck:
    """
    Token security verification using Solana Tracker's RugCheck capabilities
    """
    
    def __init__(self):
        """Initialize the RugCheck verifier"""
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        self.base_url = "https://data.solanatracker.io"
        self.session = None
        
        # Cache for security results
        self.cache = {}
        self.cache_file = "rugcheck_cache.json"
        self.cache_expiry = 3600 * 2  # 2 hours for security data
        
        # Security scoring thresholds
        self.security_thresholds = {
            'max_risk_score': 7.0,  # Maximum allowed risk score (0-10)
            'min_holder_count': 10,  # Minimum number of holders
            'max_deployer_percentage': 50,  # Max percentage deployer can hold
            'require_lp_burn': False,  # Require LP tokens to be burned
            'require_no_freeze_authority': True,  # Require no freeze authority
            'require_no_mint_authority': True,   # Require no mint authority
        }
        
        self._load_cache()
        logger.info("Solana Tracker RugCheck verifier initialized")
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded {len(self.cache)} items from RugCheck cache")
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
    
    async def get_token_security_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get comprehensive token security data from Solana Tracker
        
        Args:
            token_address: Token address to analyze
            
        Returns:
            Token security data or None on failure
        """
        # Check cache first
        cache_key = f"security_{token_address}"
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"Using cached security data for {token_address}")
            return cached_result
        
        try:
            await self.ensure_session()
            
            # Get basic token information
            headers = {"x-api-key": self.api_key}
            url = f"{self.base_url}/tokens/{token_address}"
            
            # Add timeout for API calls
            timeout = aiohttp.ClientTimeout(total=10)  # 10 second timeout
            async with self.session.get(url, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    token_data = await response.json()
                    logger.info(f"Got token data for {token_address}")
                    
                    # Get holder information with timeout and fallback
                    holders_data = []
                    try:
                        holders_url = f"{self.base_url}/tokens/{token_address}/holders"
                        async with self.session.get(holders_url, headers=headers, timeout=timeout) as holders_response:
                            if holders_response.status == 200:
                                holders_data = await holders_response.json()
                                logger.info(f"Got {len(holders_data)} holders for {token_address}")
                            else:
                                logger.warning(f"Failed to get holders for {token_address}: {holders_response.status}")
                    except Exception as e:
                        logger.warning(f"Timeout getting holders for {token_address}, proceeding without holder data: {e}")
                    
                    # Combine data
                    security_data = {
                        'token_info': token_data,
                        'holders': holders_data,
                        'analysis_timestamp': asyncio.get_event_loop().time()
                    }
                    
                    # Cache the result
                    self._add_to_cache(cache_key, security_data)
                    return security_data
                else:
                    logger.error(f"Failed to get token data: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error getting security data for {token_address}: {e}")
            return None
    
    def analyze_security_risks(self, security_data: Dict[str, Any]) -> Tuple[float, List[str]]:
        """
        Analyze security risks and return risk score and factors
        
        Args:
            security_data: Security data from Solana Tracker
            
        Returns:
            Tuple of (risk_score, risk_factors)
        """
        risk_score = 0.0
        risk_factors = []
        
        try:
            token_info = security_data.get('token_info', {})
            holders = security_data.get('holders', [])
            
            # Check token security settings
            security = token_info.get('security', {})
            
            # Risk Factor 1: Freeze Authority
            if security.get('freezeAuthority') is not None:
                risk_score += 3.0
                risk_factors.append("Has freeze authority")
            
            # Risk Factor 2: Mint Authority
            if security.get('mintAuthority') is not None:
                risk_score += 2.5
                risk_factors.append("Has mint authority")
            
            # Risk Factor 3: Low holder count
            holder_count = len(holders)
            if holder_count < self.security_thresholds['min_holder_count']:
                risk_score += 2.0
                risk_factors.append(f"Low holder count ({holder_count})")
            
            # Risk Factor 4: High deployer concentration
            if holders:
                deployer_address = token_info.get('deployer')
                if deployer_address:
                    deployer_holding = next((h for h in holders if h.get('owner') == deployer_address), None)
                    if deployer_holding:
                        total_supply = token_info.get('tokenSupply', 1)
                        deployer_percentage = (deployer_holding.get('amount', 0) / total_supply) * 100
                        if deployer_percentage > self.security_thresholds['max_deployer_percentage']:
                            risk_score += 1.5
                            risk_factors.append(f"High deployer concentration ({deployer_percentage:.1f}%)")
            
            # Risk Factor 5: LP burn status
            lp_burn = token_info.get('lpBurn', 0)
            if lp_burn < 100:
                risk_score += 1.0
                risk_factors.append(f"LP not fully burned ({lp_burn}%)")
            
            # Risk Factor 6: Very new token (less than 1 hour)
            created_at = token_info.get('createdAt', 0)
            if created_at > 0:
                age_hours = (asyncio.get_event_loop().time() * 1000 - created_at) / (1000 * 3600)
                if age_hours < 1.0:
                    risk_score += 0.5
                    risk_factors.append(f"Very new token ({age_hours:.1f}h)")
            
            # Risk Factor 7: Low liquidity relative to market cap
            market_cap_usd = token_info.get('marketCap', {}).get('usd', 0)
            liquidity_usd = token_info.get('liquidity', {}).get('usd', 0)
            if market_cap_usd > 0 and liquidity_usd > 0:
                liquidity_ratio = liquidity_usd / market_cap_usd
                if liquidity_ratio < 0.1:  # Less than 10% liquidity
                    risk_score += 1.0
                    risk_factors.append(f"Low liquidity ratio ({liquidity_ratio:.2%})")
            
            # Risk Factor 8: Bundled token
            if token_info.get('bundleId'):
                risk_score += 0.5
                risk_factors.append("Bundled token")
            
        except Exception as e:
            logger.error(f"Error analyzing security risks: {e}")
            risk_score = 10.0  # Maximum risk on error
            risk_factors.append("Analysis error")
        
        return min(risk_score, 10.0), risk_factors
    
    async def verify_token_safety(self, token_address: str, 
                                  max_risk_score: float = None) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify if a token is safe based on RugCheck analysis
        
        Args:
            token_address: Token address to verify
            max_risk_score: Maximum allowed risk score (uses default if None)
            
        Returns:
            Tuple of (is_safe, details)
        """
        if max_risk_score is None:
            max_risk_score = self.security_thresholds['max_risk_score']
        
        # Get security data
        security_data = await self.get_token_security_data(token_address)
        if not security_data:
            return False, {
                'source': 'Solana Tracker RugCheck',
                'risk_score': 10.0,
                'risk_factors': ['Failed to fetch security data'],
                'is_safe': False
            }
        
        # Analyze risks
        risk_score, risk_factors = self.analyze_security_risks(security_data)
        is_safe = risk_score <= max_risk_score
        
        details = {
            'source': 'Solana Tracker RugCheck',
            'risk_score': risk_score,
            'risk_factors': risk_factors,
            'is_safe': is_safe,
            'token_info': security_data.get('token_info', {}),
            'holder_count': len(security_data.get('holders', [])),
            'analysis_timestamp': security_data.get('analysis_timestamp')
        }
        
        logger.info(f"RugCheck analysis for {token_address}: Risk={risk_score:.1f}/10, Safe={is_safe}")
        
        return is_safe, details

async def test_rugcheck():
    """Test the RugCheck verifier"""
    verifier = SolanaTrackerRugCheck()
    
    # Test with a known token
    test_token = "DkdHUAX3VoHgimimajEDC2B2gG4KznuQeyTFC5812e9s"
    
    try:
        is_safe, details = await verifier.verify_token_safety(test_token)
        print(f"\n🔍 RugCheck Test Results:")
        print(f"Token: {test_token}")
        print(f"Safe: {is_safe}")
        print(f"Risk Score: {details['risk_score']}/10")
        print(f"Risk Factors: {details['risk_factors']}")
        print(f"Holder Count: {details['holder_count']}")
        
    finally:
        await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_rugcheck())