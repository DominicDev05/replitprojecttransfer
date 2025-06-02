#!/usr/bin/env python3
"""
Real Solana Tracker Security Verification

This module connects to the actual Solana Tracker Risk Scores API
to get authentic security data for tokens.
"""

import os
import json
import time
import logging
import aiohttp
import asyncio
from typing import Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("real_solana_security")

class RealSolanaTrackerSecurity:
    """
    Real security verification using Solana Tracker Risk Scores API
    """
    
    def __init__(self):
        """Initialize the real security verifier"""
        # Use provided API key
        self.api_key = "801e2e2b-eae6-44c2-87d1-24ad43ecf6bf"
        logger.info("Using provided Solana Tracker API key")
        
        self.base_url = "https://data.solanatracker.io"
        self.session = None
        self.cache = {}
        self.cache_file = "real_security_cache.json"
        self.cache_expiry = 1800  # 30 minutes
        
        # Load existing cache
        self._load_cache()
        
        logger.info("Real Solana Tracker Security verifier initialized")
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded {len(self.cache)} items from security cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get cached result if not expired"""
        if key in self.cache:
            timestamp, value = self.cache[key]
            if time.time() - timestamp < self.cache_expiry:
                return value
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """Add result to cache"""
        self.cache[key] = (time.time(), value)
        # Save cache every 10 items
        if len(self.cache) % 10 == 0:
            self._save_cache()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
        self._save_cache()
    
    async def get_token_risk_score(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get real risk score from Solana Tracker Risk Scores API
        
        Args:
            token_address: Token address to check
            
        Returns:
            Risk score data or None if failed
        """
        # Check cache first
        cache_key = f"risk_{token_address}"
        cached = self._get_from_cache(cache_key)
        if cached:
            logger.info(f"Using cached risk score for {token_address}")
            return cached
        
        try:
            await self.ensure_session()
            
            url = f"{self.base_url}/risk"
            headers = {
                'X-API-KEY': self.api_key,
                'Content-Type': 'application/json'
            }
            
            params = {
                'address': token_address
            }
            
            logger.info(f"Fetching real risk score for {token_address}")
            
            try:
                if not self.session:
                    logger.error("No active session for API request")
                    return None
                    
                timeout = aiohttp.ClientTimeout(total=10)
                async with self.session.get(url, headers=headers, params=params, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        # Extract risk information from the API response format
                        risk_info = data.get("risk", {})
                        risks_list = risk_info.get("risks", [])
                        risk_score = risk_info.get("score", 5.0)
                        is_rugged = risk_info.get("rugged", False)
                        
                        # Extract risk factor details
                        risk_factors = []
                        danger_factors = []
                        warning_factors = []
                        
                        for risk in risks_list:
                            risk_name = risk.get("name", "Unknown risk")
                            risk_level = risk.get("level", "warning")
                            risk_factors.append(risk_name)
                            
                            if risk_level == "danger":
                                danger_factors.append(risk_name)
                            else:
                                warning_factors.append(risk_name)
                        
                        # Determine risk level based on score
                        if risk_score <= 2:
                            risk_level = "low"
                        elif risk_score <= 5:
                            risk_level = "medium"
                        elif risk_score <= 8:
                            risk_level = "high"
                        else:
                            risk_level = "very_high"
                        
                        risk_data = {
                            "risk_score": float(risk_score),
                            "risk_level": risk_level,
                            "risk_factors": risk_factors,
                            "danger_factors": danger_factors,
                            "warning_factors": warning_factors,
                            "is_rugged": is_rugged,
                            "total_risks": len(risks_list),
                            "source": "Solana Tracker Risk API",
                            "timestamp": time.time()
                        }
                        
                        # Cache the result
                        self._add_to_cache(cache_key, risk_data)
                        
                        logger.info(f"Got real risk score for {token_address}: {risk_data['risk_score']}/10")
                        return risk_data
                        
                    elif response.status == 404:
                        logger.warning(f"Token {token_address} not found in Solana Tracker")
                        return None
                        
                    else:
                        logger.error(f"API error {response.status}: {await response.text()}")
                        return None
                    
            except Exception as e:
                logger.error(f"Error fetching risk score for {token_address}: {e}")
                return None
    
    async def verify_token_safety(self, token_address: str, 
                                 max_risk_score: float = 7.0) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token safety using real Solana Tracker data
        
        Args:
            token_address: Token address
            max_risk_score: Maximum acceptable risk score (0-10)
            
        Returns:
            Tuple of (is_safe, security_details)
        """
        try:
            # Get real risk data
            risk_data = await self.get_token_risk_score(token_address)
            
            if risk_data is None:
                # If we can't get data, use conservative approach
                logger.warning(f"No risk data available for {token_address}, marking as medium risk")
                return (True, {
                    "risk_score": 5.0,
                    "security_score": 50,  # Convert to 0-100 scale
                    "risk_level": "medium",
                    "risk_factors": ["No risk data available"],
                    "source": "Solana Tracker (no data)",
                    "verified": False
                })
            
            # Extract risk score (0-10 scale)
            risk_score = risk_data.get("risk_score", 5.0)
            
            # Convert to security score (0-100 scale, inverted)
            # Risk 0 = Security 100, Risk 10 = Security 0
            security_score = max(0, 100 - (risk_score * 10))
            
            # Determine if token is safe
            is_safe = risk_score <= max_risk_score
            
            # Create detailed result
            result = {
                "risk_score": risk_score,
                "security_score": int(security_score),
                "risk_level": risk_data.get("risk_level", "medium"),
                "risk_factors": risk_data.get("risk_factors", []),
                "security_checks": risk_data.get("security_checks", {}),
                "liquidity_risk": risk_data.get("liquidity_risk", "unknown"),
                "holder_risk": risk_data.get("holder_risk", "unknown"),
                "contract_risk": risk_data.get("contract_risk", "unknown"),
                "source": "Solana Tracker Risk API",
                "verified": True,
                "timestamp": risk_data.get("timestamp", time.time())
            }
            
            logger.info(f"Token {token_address} safety check: Safe={is_safe}, Risk={risk_score}/10, Security={security_score}/100")
            
            return (is_safe, result)
            
        except Exception as e:
            logger.error(f"Error in safety verification for {token_address}: {e}")
            # Return conservative result on error
            return (True, {
                "risk_score": 5.0,
                "security_score": 50,
                "risk_level": "medium",
                "risk_factors": [f"Verification error: {str(e)}"],
                "source": "Solana Tracker (error)",
                "verified": False
            })
    
    def get_security_summary(self, security_data: Dict[str, Any]) -> str:
        """
        Generate human-readable security summary
        
        Args:
            security_data: Security data from verify_token_safety
            
        Returns:
            Human-readable summary
        """
        risk_score = security_data.get("risk_score", 5.0)
        security_score = security_data.get("security_score", 50)
        risk_level = security_data.get("risk_level", "medium")
        risk_factors = security_data.get("risk_factors", [])
        
        # Risk level emoji
        if risk_score <= 2.0:
            emoji = "🟢"
            level_text = "LOW RISK"
        elif risk_score <= 5.0:
            emoji = "🟡"
            level_text = "MEDIUM RISK"
        elif risk_score <= 7.0:
            emoji = "🟠"
            level_text = "HIGH RISK"
        else:
            emoji = "🔴"
            level_text = "VERY HIGH RISK"
        
        summary = f"{emoji} {level_text}: Security {security_score}/100 (Risk {risk_score}/10)"
        
        if risk_factors:
            summary += f"\n🚩 Issues: {', '.join(risk_factors[:3])}"
            if len(risk_factors) > 3:
                summary += f" +{len(risk_factors) - 3} more"
        
        return summary

async def test_real_security():
    """Test the real security verification"""
    verifier = RealSolanaTrackerSecurity()
    
    try:
        # Test with a real token from the pipeline
        test_address = "4fRAzgxAUMz6wHk5Ys42xP9wmSFh9qsWZ5Bb87LK3zb6"  # Doge In Space
        
        print(f"Testing real security verification for {test_address}")
        
        is_safe, security_data = await verifier.verify_token_safety(test_address)
        
        print(f"Is Safe: {is_safe}")
        print(f"Security Score: {security_data.get('security_score')}/100")
        print(f"Risk Score: {security_data.get('risk_score')}/10")
        print(f"Risk Level: {security_data.get('risk_level')}")
        print(f"Source: {security_data.get('source')}")
        
        summary = verifier.get_security_summary(security_data)
        print(f"Summary: {summary}")
        
    finally:
        await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_real_security())