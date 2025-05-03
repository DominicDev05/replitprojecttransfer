"""
Helius API Integration Module

This module provides a reliable alternative to SolScan for token verification
by interacting with the Helius API for Solana.
"""

import os
import time
import logging
import asyncio
import aiohttp
from typing import Dict, List, Optional, Tuple, Any
from tenacity import retry, stop_after_attempt, wait_exponential

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
HELIUS_API_KEY = os.environ.get('HELIUS_API_KEY')
HELIUS_BASE_URL = 'https://api.helius.xyz/v0'
MAX_RETRIES = 5
REQUEST_TIMEOUT = 10  # seconds

class HeliusAPI:
    """
    Helius API client for reliable Solana token data retrieval
    """
    
    def __init__(self):
        """Initialize the Helius API client"""
        self.api_key = HELIUS_API_KEY
        if not self.api_key:
            logger.error("Helius API key not found in environment variables")
            raise ValueError("HELIUS_API_KEY environment variable is required")
        
        self.session = None
    
    async def _ensure_session(self):
        """Ensure that an aiohttp session exists"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            )
    
    async def close(self):
        """Close the aiohttp session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    @retry(
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def _make_request(self, endpoint: str, params: Dict = None) -> Tuple[bool, Any]:
        """
        Make a request to the Helius API with retry logic
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            
        Returns:
            Tuple of (success, response_data)
        """
        await self._ensure_session()
        
        url = f"{HELIUS_BASE_URL}{endpoint}"
        
        # Ensure API key is included
        if params is None:
            params = {}
        
        params['api-key'] = self.api_key
        
        try:
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return True, data
                elif response.status == 429:
                    logger.warning(f"Rate limit exceeded, retrying in 2 seconds")
                    await asyncio.sleep(2)
                    raise Exception("Rate limit exceeded")
                else:
                    error_text = await response.text()
                    logger.error(f"Helius API error ({response.status}): {error_text}")
                    return False, None
        except asyncio.TimeoutError:
            logger.warning("Connection timeout from Helius API")
            raise Exception("Connection timeout")
        except Exception as e:
            logger.error(f"Error requesting Helius API: {str(e)}")
            raise
    
    async def get_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get detailed token information
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token information or None if not found
        """
        endpoint = f"/tokens?tokenAddresses[]={token_address}"
        success, data = await self._make_request(endpoint)
        
        if success and data and isinstance(data, list) and len(data) > 0:
            return data[0]
        return None
    
    async def get_account_tokens(self, wallet_address: str) -> List[Dict]:
        """
        Get tokens owned by a specific address
        
        Args:
            wallet_address: Wallet address
            
        Returns:
            List of token information
        """
        endpoint = f"/addresses/{wallet_address}/tokens"
        success, data = await self._make_request(endpoint)
        
        if success and data and isinstance(data, list):
            return data
        return []
    
    async def get_token_holders(self, token_address: str, limit: int = 100) -> List[Dict]:
        """
        Get token holders
        
        Args:
            token_address: Token mint address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders
        """
        endpoint = f"/tokens/{token_address}/holders"
        params = {'limit': limit}
        success, data = await self._make_request(endpoint, params)
        
        if success and data and 'holders' in data:
            return data['holders']
        return []
    
    async def check_token_security(self, token_address: str) -> Dict:
        """
        Check token security metrics and holder distribution
        
        Args:
            token_address: Token mint address
            
        Returns:
            Security assessment results
        """
        security_result = {
            'is_verified': False,
            'top_holder_percentage': 0,
            'holder_count': 0,
            'top_holders': [],
            'security_score': 0,
            'token_data': None,
            'error': None
        }
        
        try:
            # Get token info
            token_info = await self.get_token_info(token_address)
            if not token_info:
                security_result['error'] = "Token not found"
                return security_result
            
            security_result['token_data'] = token_info
            
            # Get token holders
            holders = await self.get_token_holders(token_address)
            if not holders:
                security_result['error'] = "No holder information available"
                return security_result
            
            # Calculate distribution
            security_result['holder_count'] = len(holders)
            
            if holders and len(holders) > 0:
                # Sort by balance
                sorted_holders = sorted(holders, key=lambda h: float(h.get('amount', 0)), reverse=True)
                security_result['top_holders'] = sorted_holders[:5]
                
                # Calculate top holder percentage
                total_supply = token_info.get('supply', 0)
                if total_supply and float(total_supply) > 0:
                    top_holder_amount = float(sorted_holders[0].get('amount', 0))
                    security_result['top_holder_percentage'] = (top_holder_amount / float(total_supply)) * 100
            
            # Calculate security score
            security_result['security_score'] = self._calculate_security_score(
                security_result['top_holder_percentage'],
                security_result['holder_count']
            )
            
            # Set verification status
            security_result['is_verified'] = security_result['security_score'] >= 50
            
            return security_result
        except Exception as e:
            logger.error(f"Error checking token security: {str(e)}")
            security_result['error'] = str(e)
            return security_result
    
    def _calculate_security_score(self, top_holder_percentage: float, holder_count: int) -> int:
        """
        Calculate security score based on holder distribution
        
        Args:
            top_holder_percentage: Percentage of supply held by top holder
            holder_count: Number of token holders
            
        Returns:
            Security score (0-100)
        """
        # Lower top holder percentage is better
        holder_score = max(0, 100 - top_holder_percentage)
        
        # More holders is better (up to a point)
        count_score = min(100, holder_count / 5)
        
        # Weight the scores (holder distribution is more important)
        weighted_score = (holder_score * 0.7) + (count_score * 0.3)
        
        return int(weighted_score)

# Standalone testing
async def test_helius_api():
    """Test the Helius API client"""
    helius = HeliusAPI()
    
    try:
        # Test with a known token (Bonk)
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Get token info
        token_info = await helius.get_token_info(token_address)
        print(f"Token info: {token_info}")
        
        # Get security assessment
        security = await helius.check_token_security(token_address)
        print(f"Security assessment: {security}")
        
    finally:
        await helius.close()

if __name__ == "__main__":
    asyncio.run(test_helius_api())