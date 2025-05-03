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
import json
from typing import Dict, List, Optional, Tuple, Any
from tenacity import retry, stop_after_attempt, wait_exponential

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
HELIUS_API_KEY = os.environ.get('HELIUS_API_KEY')
HELIUS_BASE_URL = 'https://api.helius.xyz/v0'

# Define the correct RPC URL
HELIUS_RPC_URL = f'https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}'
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
            
    @retry(
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def _make_rpc_request(self, method: str, params: List = None) -> Tuple[bool, Any]:
        """
        Make a JSON-RPC request to the Helius RPC endpoint
        
        Args:
            method: RPC method name
            params: RPC parameters
            
        Returns:
            Tuple of (success, response_data)
        """
        await self._ensure_session()
        
        if params is None:
            params = []
        
        payload = {
            "jsonrpc": "2.0",
            "id": str(int(time.time() * 1000)),
            "method": method,
            "params": params
        }
        
        try:
            async with self.session.post(HELIUS_RPC_URL, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    if "error" in data:
                        logger.error(f"Helius RPC error: {data['error']}")
                        return False, None
                    return True, data.get("result")
                elif response.status == 429:
                    logger.warning(f"Rate limit exceeded, retrying in 2 seconds")
                    await asyncio.sleep(2)
                    raise Exception("Rate limit exceeded")
                else:
                    error_text = await response.text()
                    logger.error(f"Helius RPC error ({response.status}): {error_text}")
                    return False, None
        except asyncio.TimeoutError:
            logger.warning("Connection timeout from Helius RPC")
            raise Exception("Connection timeout")
        except Exception as e:
            logger.error(f"Error requesting Helius RPC: {str(e)}")
            raise
    
    async def get_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get detailed token information
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token information or None if not found
        """
        # First try using RPC getTokenInfo method
        success, data = await self._make_rpc_request("getTokenInfo", [token_address])
        
        if success and data:
            return data
        
        # Fallback to getTokenLargestAccounts which has basic information
        success, accounts_data = await self._make_rpc_request("getTokenLargestAccounts", [token_address])
        
        if success and accounts_data:
            # Construct minimal token info
            return {
                "address": token_address,
                "accounts": accounts_data,
                "supply": sum(account.get("amount", 0) for account in accounts_data)
            }
            
        # Last resort fallback to getAccountInfo
        success, account_info = await self._make_rpc_request("getAccountInfo", [token_address])
        
        if success and account_info:
            return {
                "address": token_address,
                "accountInfo": account_info
            }
            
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
        # Helius doesn't have a direct token holders endpoint
        # We'll use the balance API to get balances for this token
        endpoint = f"/tokens/{token_address}/balances"
        params = {'limit': limit}
        success, data = await self._make_request(endpoint, params)
        
        if success and data and isinstance(data, list):
            # Convert to holders format
            holders = []
            for balance in data:
                holders.append({
                    'owner': balance.get('owner', ''),
                    'amount': balance.get('amount', 0),
                    'percentage': balance.get('percentage', 0)
                })
            return holders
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
            # Get token info using the correct endpoint
            token_info = await self.get_token_info(token_address)
            if not token_info:
                security_result['error'] = "Token not found"
                return security_result
            
            security_result['token_data'] = token_info
            
            # Get additional token data using the /v0/token endpoint
            # (This endpoint has token program info, mint info, etc.)
            endpoint = f"/token?tokenAddress={token_address}"
            success, token_data = await self._make_request(endpoint)
            
            if success and token_data:
                # Merge additional data into token_info
                if not isinstance(token_info, dict):
                    token_info = {}
                token_info.update(token_data)
                security_result['token_data'] = token_info
                
                # Check if this is a verified token (present in the NFT collections)
                if 'symbol' in token_info and token_info.get('symbol', '').lower() != 'unknown':
                    security_result['is_verified'] = True
            
            # Calculate supply if available
            supply = token_info.get('supply', 0)
            if not supply and 'tokenInfo' in token_info:
                supply = token_info.get('tokenInfo', {}).get('supply', 0)
            
            try:
                # Attempt to get token balances
                endpoint = f"/token-distribution?tokenAddress={token_address}"
                success, distribution_data = await self._make_request(endpoint)
                
                if success and distribution_data:
                    # Extract holder information
                    if 'holderCount' in distribution_data:
                        security_result['holder_count'] = distribution_data['holderCount']
                    
                    if 'holders' in distribution_data and len(distribution_data['holders']) > 0:
                        holders = distribution_data['holders']
                        security_result['top_holders'] = holders[:5]
                        
                        # Calculate top holder percentage if we have supply info
                        if supply and float(supply) > 0 and len(holders) > 0:
                            top_holder_amount = float(holders[0].get('amount', 0))
                            security_result['top_holder_percentage'] = (top_holder_amount / float(supply)) * 100
            except Exception as distribution_error:
                logger.warning(f"Error getting token distribution: {str(distribution_error)}")
                # Continue without distribution data
            
            # Calculate security score
            security_result['security_score'] = self._calculate_security_score(
                security_result['top_holder_percentage'],
                security_result['holder_count']
            )
            
            # Adjust verification status based on security score if not already verified
            if not security_result['is_verified']:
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